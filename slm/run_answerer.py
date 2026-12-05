"""
Method C of prompts/sol_round2_vs_human.md: an answerer model writes one SPARQL query per graph,
question and seed. This script only generates and syntax-checks the queries (inside the GPU job,
without any graph). Running them on the graphs and scoring is a separate CPU step.

    python slm/run_answerer.py --answerer gemma-4-31b --base-url http://127.0.0.1:8000/v1 \
        --served-model google/gemma-4-31B-it [--graphs human ...] [--questions T1 ...] [--seeds 1 2 3]

Per run it writes, under results/answerer_r2/<answerer>/<graph>/:
    <ID>_s<seed>.json      attempts, token counts, finish reasons, whether the final query parses
    <ID>_s<seed>.rq        the final query (the last attempt's, parsing or not), if there is one
    log/<ID>_s<seed>/      prompt.txt, and per attempt the raw response, the thinking and the answer
A run that already has its .json is skipped, so a stopped job can be resumed.
"""
import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import make_answer_prompt as mp  # noqa: E402

OUT = os.path.join(ROOT, "results", "answerer_r2")
BLOCK_RE = re.compile(r"```[ \t]*(?P<lang>[A-Za-z0-9_+-]*)[ \t]*\n(?P<body>.*?)```", re.S)
with open(os.path.join(HERE, "answerer_config.json"), encoding="utf-8") as f:
    CONFIG = json.load(f)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def split_thinking(message):
    """(thinking, answer) of a chat message; falls back to the tags if the server left them in."""
    content = message.get("content") or ""
    thinking = message.get("reasoning") or message.get("reasoning_content") or ""
    for close in ("</think>", "<channel|>"):
        if close in content:
            head, _, tail = content.rpartition(close)
            thinking = (thinking + "\n" if thinking else "") + head
            content = tail
    return thinking, content.lstrip("\n")


def last_sparql_block(answer):
    found = [m.group("body") for m in BLOCK_RE.finditer(answer) if m.group("lang").lower() == "sparql"]
    return found[-1].strip() if found else None


def parse_error(query):
    """None if pyoxigraph parses the query, else the parser's message. Uses an empty store: no graph."""
    import pyoxigraph as ox
    try:
        ox.Store().query(query)
        return None
    except SyntaxError as e:
        return str(e)
    except Exception as e:                       # evaluation problems on an empty store are not syntax errors
        return None if "syntax" not in type(e).__name__.lower() else str(e)


def sampling(answerer):
    s = answerer["sampling"]
    if isinstance(s, dict):
        return s, "slm/answerers.json"
    from common import snapshot_dir
    with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    src = os.path.join(snapshot_dir(cfg["sampling_from"]), "generation_config.json")
    with open(src, encoding="utf-8") as f:
        gen = json.load(f)
    return {k: gen[k] for k in cfg["sampling_keys"]}, src


def one_run(args, answerer, samp, graph, qid, seed):
    base = os.path.join(OUT, args.answerer, graph)
    name = f"{qid}_s{seed}"
    run_path = os.path.join(base, name + ".json")
    if os.path.exists(run_path):
        return name, "skipped"
    log = os.path.join(base, "log", name)
    prompt = mp.make_prompt(graph, qid)
    write(os.path.join(log, "prompt.txt"), prompt)
    msgs = [{"role": "user", "content": prompt}]
    run = {"answerer": args.answerer, "model": answerer["repo"], "revision": answerer["revision"], "graph": graph,
           "question": qid, "seed": seed, "sampling": samp, "max_tokens": CONFIG["max_tokens"], "thinking": True,
           "prompt_chars": len(prompt), "attempts": [], "final_query_parses": False, "has_query": False}
    query = None
    for k in range(1, CONFIG["max_attempts"] + 1):
        body = {"model": args.served_model, "messages": msgs, "max_tokens": CONFIG["max_tokens"], "seed": seed,
                "chat_template_kwargs": {"enable_thinking": True}, **samp}
        t0 = time.time()
        r = requests.post(args.base_url + "/chat/completions", json=body, timeout=3 * 3600)
        seconds = round(time.time() - t0, 1)
        if r.status_code != 200:                 # infrastructure problem: leave no .json, so the run is redone
            write(os.path.join(log, f"attempt_{k}_http_error.txt"), f"HTTP {r.status_code}\n{r.text}\n")
            return name, f"HTTP {r.status_code}"
        resp = r.json()
        choice = resp["choices"][0]
        thinking, answer = split_thinking(choice["message"])
        write(os.path.join(log, f"attempt_{k}_raw.json"), json.dumps(resp, indent=1))
        write(os.path.join(log, f"attempt_{k}_thinking.txt"), thinking)
        write(os.path.join(log, f"attempt_{k}_response.txt"), answer)
        block = last_sparql_block(answer)
        error = CONFIG["no_block_feedback"] if block is None else parse_error(block)
        if block is not None:
            query = block
            write(os.path.join(log, f"attempt_{k}.rq"), block + "\n")
        usage = resp.get("usage") or {}
        run["attempts"].append({
            "attempt": k, "prompt_tokens": usage.get("prompt_tokens"), "output_tokens": usage.get("completion_tokens"),
            "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            "finish_reason": choice.get("finish_reason"), "generation_seconds": seconds,
            "thinking_chars": len(thinking), "answer_chars": len(answer), "has_query": block is not None,
            "parser_error": error})
        if error is None:
            run["final_query_parses"] = True
            break
        msgs = msgs + [{"role": "assistant", "content": answer},
                       {"role": "user", "content": "The query was checked with a SPARQL parser. It says:\n\n" + error +
                        "\n\nSend the corrected query in one fenced block that starts with ```sparql."}]
    run["has_query"] = query is not None
    run["attempts_used"] = len(run["attempts"])
    if query is not None:
        write(os.path.join(base, name + ".rq"), query + "\n")
    write(run_path, json.dumps(run, indent=1))   # written last: marks the run as generated
    return name, f"attempts={run['attempts_used']} parses={run['final_query_parses']}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--answerer", required=True, help="key in slm/answerers.json")
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--served-model", required=True)
    ap.add_argument("--graphs", nargs="*")
    ap.add_argument("--questions", nargs="*")
    ap.add_argument("--seeds", nargs="*", type=int, default=[1, 2, 3])
    ap.add_argument("--workers", type=int, default=CONFIG["workers"])
    args = ap.parse_args()
    with open(os.path.join(HERE, "answerers.json"), encoding="utf-8") as f:
        answerer = json.load(f)[args.answerer]
    samp, samp_src = sampling(answerer)
    graphs = args.graphs or mp.loading_graphs()
    qids = args.questions or list(mp.questions())
    print(f"answerer {args.answerer} ({answerer['repo']} @ {answerer['revision']}), sampling {samp} from {samp_src}, "
          f"max_tokens {CONFIG['max_tokens']}, {len(graphs)} graphs x {len(qids)} questions x {len(args.seeds)} seeds", flush=True)
    for g in graphs:                              # build parts are parsed once, before the threads start
        mp.build_part(g)
    jobs = [(g, q, s) for g in graphs for q in qids for s in args.seeds]
    bad = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(one_run, args, answerer, samp, g, q, s) for g, q, s in jobs]
        for (g, q, s), fut in zip(jobs, futures):
            try:
                name, status = fut.result()
            except Exception as e:
                name, status = f"{q}_s{s}", f"ERROR {type(e).__name__}: {e}"
            bad += status.startswith(("HTTP", "ERROR"))
            print(f"{g} {name}: {status}", flush=True)
    print(f"done: {len(jobs)} runs, {bad} with an infrastructure error", flush=True)
    sys.exit(2 if bad else 0)


if __name__ == "__main__":
    main()
