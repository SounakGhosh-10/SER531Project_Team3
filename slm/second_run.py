"""
Method B: record the second run of the rewritten queries that hit the time limit.

    python slm/second_run.py --tag limit2h --jobs 3198820 3198821 3198822 3198823 3198824

Why there is a second run. The first run of a build's rewritten queries has a 900 s limit per query.
On `qwen3.5-27b-r2-s1` B3 hit that limit on node sc100 (job 3197364), and the same query text finished
in 223 s on node scc003 (job 3198820): how long a query takes depends on the node the job lands on.
So every rewritten query that hit the limit was run once more, with the same text, by

    sbatch --export=ALL,TAG=limit2h,TIMEOUT=7200 slm/jobs/exec_answers.sbatch ported <builder>

which writes to results/work_r2/exec_trials/limit2h/<builder>/ (git-ignored). This script copies the
second run of those queries, and only of those, into the tracked result file:

    results/vs_human_r2/<builder>.json     key B_second_run_of_timeouts
    results/sparql_r2/<builder>/<ID>.second_run.result.csv

The rule, the same for every build: the second run counts if it finished within the same 900 s. Then
its answer is scored and results/COMPARISON_r2.md marks the cell. If the second run also needed
more than 900 s, the cell stays a timeout (score 0), and the time and score of the second run are
only listed. The first run stays in B_rewritten_gold_queries unchanged. Nothing here runs a query.
"""
import argparse
import glob
import json
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
VS = os.path.join(ROOT, "results", "vs_human_r2")
PORTED = os.path.join(ROOT, "results", "sparql_r2")
LOGS = os.path.join(HERE, "jobs", "logs")
LIMIT_S = 900
HEAD = re.compile(r"host=(\S+) job=(\d+) mode=ported graphs=(\S+)")


def log_heads():
    """[(job, host, builder, is_full_run)] of every method B job log."""
    out = []
    for path in glob.glob(os.path.join(LOGS, "exec_answers_*.log")):
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
        m = HEAD.search(text)
        if m:
            out.append((int(m.group(2)), m.group(1), m.group(3), f"{m.group(3)} T1:" in text))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--jobs", type=int, nargs="+", required=True, help="job ids of the second runs")
    args = ap.parse_args()
    heads = log_heads()
    for job, host, builder, _ in sorted(h for h in heads if h[0] in args.jobs):
        trial = os.path.join(ROOT, "results", "work_r2", "exec_trials", args.tag, builder)
        trial_path = os.path.join(trial, "vs.json")
        if not os.path.exists(trial_path):
            print(f"{builder}: second run (job {job}) has not written its results yet")
            continue
        with open(trial_path, encoding="utf-8") as f:
            second = json.load(f)["B_rewritten_gold_queries"]
        doc_path = os.path.join(VS, builder + ".json")
        with open(doc_path, encoding="utf-8") as f:
            doc = json.load(f)
        first = doc["B_rewritten_gold_queries"]["questions"]
        firsts = sorted(h for h in heads if h[2] == builder and h[3] and h[0] not in args.jobs)
        questions = {}
        for q, r in first.items():
            if (r.get("execution") or {}).get("status") != "timeout":
                continue
            s = second["questions"][q]
            ex = s["execution"]
            counts = ex.get("status") == "ok" and ex.get("seconds") is not None and ex["seconds"] <= LIMIT_S
            questions[q] = {"execution": ex, "score": s["score"], "counts": counts}
            src = os.path.join(trial, q + ".result.csv")
            if ex.get("status") == "ok" and os.path.exists(src):
                shutil.copyfile(src, os.path.join(PORTED, builder, q + ".second_run.result.csv"))
            print(f"{builder} {q}: second run {ex.get('status')} {ex.get('seconds')}s exact={s['score']['exact']} "
                  f"f1={s['score']['f1']} -> {'counts' if counts else 'does not count (over ' + str(LIMIT_S) + ' s)'}")
        doc["B_second_run_of_timeouts"] = {
            "rule": f"a rewritten query that hit the {LIMIT_S} s limit was run once more with the same text; "
                    f"the second run counts if it finished within {LIMIT_S} s",
            "limit_that_counts_s": LIMIT_S, "timeout_s_of_the_second_run": second.get("timeout_s"),
            "job": job, "host": host,
            "first_run_job": firsts[0][0] if firsts else None, "first_run_host": firsts[0][1] if firsts else None,
            "questions": questions}
        with open(doc_path, "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=1)
        if not questions:
            print(f"{builder}: no query hit the limit in the first run")


if __name__ == "__main__":
    main()
