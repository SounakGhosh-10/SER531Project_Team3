"""
Assemble the build prompt. It is identical for every builder except for the builder id.

    python slm/make_prompt.py qwen3.5-9b-s1          # writes builds/<builder>/log/prompt.txt
    python slm/make_prompt.py qwen3.5-9b-s1 --print  # print the user message, write nothing

The prompt is a fixed system message plus one user message:
  1. a header line with the builder id
  2. the task files, each under "### <path>" inside a fenced block
  3. every "<builder>" replaced by the builder id
  4. the closing instruction
"""
import argparse
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BUILDS, MODELS, ROOT, snapshot_dir  # noqa: E402

SYSTEM = "You are an ontology engineer."

FILES = [
    "build_pack/README.md",
    "build_pack/competency_questions.md",
    "build_pack/tdb_schema.md",
    "build_pack/tdb_sample_rows.csv",
    "build_pack/substance_crosswalk.csv",
    "build_pack/sawgraph_example.ttl",
    "ontologies/contaminoso__v1__contaminoso_core.ttl",
    "ontologies/contaminoso__v1__contaminoso_dsstox_ext.ttl",
    "ontologies/contaminoso__v1__contaminoso_materialSample_ext.ttl",
    "build_pack/mapping_format.md",
    "build_pack/mapping_template.json",
]

CLOSING = ("Return exactly two fenced code blocks: first a ```turtle block containing the complete "
           "extension.ttl, then a ```json block containing the complete mapping.json.")


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def user_message(builder):
    texts = [(p, read(p)) for p in FILES]
    # Some task files contain ``` fences themselves, so the outer fence must be longer than
    # the longest backtick run in any of them. One fence length is used for every file.
    longest = max((len(m) for _, t in texts for m in re.findall(r"`+", t)), default=0)
    fence = "`" * max(3, longest + 1)
    parts = ["Your builder id is <builder>."]
    for path, text in texts:
        parts.append(f"### {path}\n\n{fence}\n{text.rstrip(chr(10))}\n{fence}")
    parts.append(CLOSING)
    return "\n\n".join(parts).replace("<builder>", builder)


def messages(builder):
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user_message(builder)}]


def token_counts(builder):
    """Token count of the prompt under each model's tokenizer (text only, and with the chat template)."""
    from tokenizers import Tokenizer
    out = {}
    msgs = messages(builder)
    for size in MODELS:
        tok_path = os.path.join(snapshot_dir(size), "tokenizer.json")
        if not os.path.exists(tok_path):
            out[size] = None
            continue
        tok = Tokenizer.from_file(tok_path)
        n_sys = len(tok.encode(msgs[0]["content"], add_special_tokens=False).ids)
        n_user = len(tok.encode(msgs[1]["content"], add_special_tokens=False).ids)
        out[size] = {"repo": MODELS[size]["repo"], "system_tokens": n_sys, "user_tokens": n_user,
                     "text_tokens": n_sys + n_user}
    return out


def write_prompt(builder, count_tokens=True):
    log_dir = os.path.join(BUILDS, builder, "log")
    os.makedirs(log_dir, exist_ok=True)
    msgs = messages(builder)
    text = f"=== system ===\n{msgs[0]['content']}\n\n=== user ===\n{msgs[1]['content']}\n"
    with open(os.path.join(log_dir, "prompt.txt"), "w", encoding="utf-8") as f:
        f.write(text)
    info = {"builder": builder, "files": FILES,
            "user_message_sha256": hashlib.sha256(msgs[1]["content"].encode()).hexdigest(),
            "user_message_chars": len(msgs[1]["content"])}
    if count_tokens:
        info["tokens_by_model_tokenizer"] = token_counts(builder)
    with open(os.path.join(log_dir, "prompt_tokens.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2)
    return msgs, info


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("builder")
    ap.add_argument("--print", action="store_true", help="print the user message and write nothing")
    args = ap.parse_args()
    if args.print:
        sys.stdout.write(user_message(args.builder) + "\n")
        return
    _, info = write_prompt(args.builder)
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
