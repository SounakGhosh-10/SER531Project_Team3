"""
Run one model build: generate, parse, validate, feed errors back, up to 5 attempts.

    python slm/run_build.py qwen3.5-9b-s1 --base-url http://localhost:8000/v1

The vLLM server is started by the Slurm job (slm/jobs/). The model gets exactly two things:
the prompt from make_prompt.py and, after a failed attempt, the validator's error lines pasted
unchanged into the fixed feedback template. Nothing the model returns is edited.

Files written under builds/<builder>/:
    log/prompt.txt, log/prompt_tokens.json
    log/attempt_<k>_response.txt     the answer, thinking removed
    log/attempt_<k>_thinking.txt     the thinking
    log/attempt_<k>_raw.json         the server's full response
    log/attempt_<k>_feedback.txt     the feedback sent after attempt k (absent when it passed)
    log/attempt_<k>_result.json      stage results and errors of attempt k
    log/attempt_<k>/<builder>/       the files of attempt k and the loader's output for them
    extension.ttl, mapping.json      the last attempt's files (plus the loader's output, if it loaded)
    run.json                         model, settings, per-attempt tokens / seconds / stages, final status

A run that was interrupted resumes from its logged attempts: finished attempts are replayed from
disk, not generated again.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_prompt  # noqa: E402
import validate  # noqa: E402
from common import BUILDS, MODELS, parse_builder, snapshot_dir  # noqa: E402

CONFIG = validate.CONFIG

FEEDBACK = ("The files you returned have these problems:\n\n{errors}\n\n"
            "Fix them and return both complete files again, as two fenced code blocks "
            "(turtle first, then json).")

# A fenced block: an opening line of 3+ backticks followed by the language, and a closing line of
# the same number of backticks. An unterminated block (answer cut off) is not a block.
BLOCK_RE = re.compile(r"^[ \t]*(?P<fence>`{3,})[ \t]*(?P<lang>[A-Za-z0-9_+-]*)[^\n]*\n(?P<body>.*?)^[ \t]*(?P=fence)[ \t]*$",
                      re.S | re.M)
THINK_RE = re.compile(r"<think>.*?</think>", re.S)


def split_thinking(message):
    """Return (thinking, answer) from a chat completion message."""
    content = message.get("content") or ""
    thinking = message.get("reasoning") or message.get("reasoning_content") or ""
    # If the server's reasoning parser did not separate the thinking, do it here.
    if "</think>" in content:
        head, _, tail = content.rpartition("</think>")
        thinking = (thinking + "\n" if thinking else "") + head.replace("<think>", "")
        content = tail
    return thinking, content.lstrip("\n")


def last_block(answer, lang):
    """Body of the last fenced block whose language tag is `lang` (case-insensitive), or None."""
    found = [m.group("body") for m in BLOCK_RE.finditer(answer) if m.group("lang").lower() == lang]
    return found[-1] if found else None


def sampling_params():
    src = os.path.join(snapshot_dir(CONFIG["sampling_from"]), "generation_config.json")
    with open(src, encoding="utf-8") as f:
        gen = json.load(f)
    return {k: gen[k] for k in CONFIG["sampling_keys"]}, src


def gpu_info():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                             stdout=subprocess.PIPE, text=True, timeout=30).stdout.strip()
        return [ln.strip() for ln in out.split("\n") if ln.strip()]
    except Exception as e:
        return [f"unknown ({e})"]


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("builder")
    ap.add_argument("--base-url", default=os.environ.get("VLLM_BASE_URL", "http://localhost:8000/v1"))
    ap.add_argument("--served-model", default=None, help="model name the server answers to (default: the repo id)")
    ap.add_argument("--tensor-parallel", type=int, default=1, help="recorded in run.json")
    args = ap.parse_args()

    builder = args.builder
    size, seed = parse_builder(builder)
    model = MODELS[size]
    served = args.served_model or model["repo"]
    build_dir = os.path.join(BUILDS, builder)
    log_dir = os.path.join(build_dir, "log")
    run_path = os.path.join(build_dir, "run.json")
    if os.path.exists(run_path) and read_json(run_path).get("final_status") in ("passed", "failed_after_5"):
        print(f"{builder}: already finished ({read_json(run_path)['final_status']}); nothing to do")
        return

    msgs, prompt_info = make_prompt.write_prompt(builder)
    sampling, sampling_src = sampling_params()
    root = args.base_url[:-3] if args.base_url.endswith("/v1") else args.base_url
    try:
        vllm_version = requests.get(root + "/version", timeout=30).json().get("version")
    except Exception:
        vllm_version = None
    try:
        import vllm
        vllm_version = vllm_version or vllm.__version__
    except Exception:
        pass

    run = {
        "builder": builder, "model": model["repo"], "model_commit": model["revision"], "seed": seed,
        "vllm_version": vllm_version, "gpu": gpu_info(), "tensor_parallel": args.tensor_parallel,
        "dtype": "bfloat16", "quantization": None, "thinking": True,
        "sampling": sampling, "sampling_source": sampling_src,
        "max_tokens": CONFIG["max_tokens"], "max_model_len": CONFIG["max_model_len"],
        "max_attempts": CONFIG["max_attempts"], "validation_config": CONFIG,
        "prompt_user_sha256": prompt_info["user_message_sha256"],
        "prompt_text_tokens": prompt_info.get("tokens_by_model_tokenizer", {}).get(size),
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"), "host": os.uname().nodename,
        "started": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "attempts": [], "final_status": None,
    }

    last_dir = None
    passed = False
    for k in range(1, CONFIG["max_attempts"] + 1):
        raw_path = os.path.join(log_dir, f"attempt_{k}_raw.json")
        result_path = os.path.join(log_dir, f"attempt_{k}_result.json")
        attempt_dir = os.path.join(log_dir, f"attempt_{k}", builder)
        if os.path.exists(raw_path) and os.path.exists(result_path):
            result = read_json(result_path)          # resume: replay a finished attempt from disk
            answer = result["answer_for_history"]
            print(f"{builder}: attempt {k} replayed from log", flush=True)
        else:
            body = {
                "model": served, "messages": msgs, "max_tokens": CONFIG["max_tokens"], "seed": seed,
                "chat_template_kwargs": {"enable_thinking": True}, **sampling,
            }
            t0 = time.time()
            r = requests.post(args.base_url + "/chat/completions", json=body, timeout=6 * 3600)
            seconds = round(time.time() - t0, 1)
            if r.status_code != 200:
                # Infrastructure problem (server down, context overflow, ...): stop without a final
                # status so the run can be resumed after the infrastructure is fixed.
                write(os.path.join(log_dir, f"attempt_{k}_http_error.txt"), f"HTTP {r.status_code}\n{r.text}\n")
                run["infrastructure_error"] = f"attempt {k}: HTTP {r.status_code}: {r.text[:500]}"
                write(run_path, json.dumps(run, indent=2))
                print(f"{builder}: attempt {k} HTTP {r.status_code}: {r.text[:300]}", flush=True)
                sys.exit(2)
            resp = r.json()
            choice = resp["choices"][0]
            thinking, answer = split_thinking(choice["message"])
            write(os.path.join(log_dir, f"attempt_{k}_thinking.txt"), thinking)
            write(os.path.join(log_dir, f"attempt_{k}_response.txt"), answer)

            os.makedirs(attempt_dir, exist_ok=True)
            ttl, js = last_block(answer, "turtle"), last_block(answer, "json")
            if ttl is not None:
                write(os.path.join(attempt_dir, "extension.ttl"), ttl)
            if js is not None:
                write(os.path.join(attempt_dir, "mapping.json"), js)
            t1 = time.time()
            val = validate.validate(attempt_dir, have_turtle=ttl is not None, have_json=js is not None)
            usage = resp.get("usage") or {}
            result = {
                "attempt": k, "prompt_tokens": usage.get("prompt_tokens"),
                "output_tokens": usage.get("completion_tokens"),
                "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
                "finish_reason": choice.get("finish_reason"), "generation_seconds": seconds,
                "validation_seconds": round(time.time() - t1, 1),
                "thinking_chars": len(thinking), "answer_chars": len(answer),
                "stages": val["stages"], "errors": val["errors"], "passed": not val["errors"],
                "answer_for_history": answer,
            }
            write(result_path, json.dumps(result, indent=2))
            write(raw_path, json.dumps(resp, indent=2))   # written last: marks the attempt as complete
            print(f"{builder}: attempt {k} finish={result['finish_reason']} out_tokens={result['output_tokens']} "
                  f"gen={seconds}s errors={len(val['errors'])}", flush=True)

        run["attempts"].append({key: v for key, v in result.items() if key != "answer_for_history"})
        last_dir = attempt_dir
        if result["passed"]:
            passed = True
            break
        feedback = FEEDBACK.format(errors="\n".join(result["errors"]))
        write(os.path.join(log_dir, f"attempt_{k}_feedback.txt"), feedback)
        # History: prompt, previous answers with their thinking removed, then each feedback turn.
        msgs = msgs + [{"role": "assistant", "content": answer}, {"role": "user", "content": feedback}]

    # Keep the last attempt's files (and whatever the loader produced for them) as the build.
    for name in ("extension.ttl", "mapping.json", "tdb_data.ttl", "load_report.json", "row_nodes.json"):
        src = os.path.join(last_dir, name)
        if os.path.exists(src):
            shutil.copyfile(src, os.path.join(build_dir, name))
    run["final_status"] = "passed" if passed else "failed_after_5"
    run["attempts_used"] = len(run["attempts"])
    run["finished"] = time.strftime("%Y-%m-%d %H:%M:%S %Z")
    run.pop("infrastructure_error", None)
    write(run_path, json.dumps(run, indent=2))
    print(f"{builder}: {run['final_status']} after {run['attempts_used']} attempt(s)", flush=True)


if __name__ == "__main__":
    main()
