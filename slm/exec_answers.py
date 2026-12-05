"""
Run queries on a build's combined graph and score the answers against the ground truth.

Method C (LLM answerer): every final query of every answerer for one graph.

    python slm/exec_answers.py answerer --graph human [--answerers qwen3.5-27b gemma-4-31b]

It adds "execution" and "score" to results/answerer_r2/<answerer>/<graph>/<ID>_s<seed>.json and
writes the result rows next to it as <ID>_s<seed>.result.csv. Runs that already have a score are
skipped.

Method B (rewritten gold queries): the queries in results/sparql_r2/<graph>/<ID>.rq.

    python slm/exec_answers.py ported --graph qwen3.5-27b-r2-s1

It writes results/sparql_r2/<graph>/<ID>.result.csv and results/vs_human_r2/<graph>.json.

S1, S2 and S3 use no TDB term, so their gold queries are the same text for every build. They are
kept once in results/sparql_r2/sawgraph_only/ (S1 and S2 copied unchanged from the human build, S3
the proposed file) and run on one build with

    python slm/exec_answers.py ported --graph qwen3.5-27b-r2-s1 --sawgraph-only

One time limit for every query in both methods: TIMEOUT_S seconds, the limit the gold queries were
first run with. A query that hits it, fails, or does not parse counts as no answer (an empty
answer set). Scoring follows slm/answer_keys.json (slm/score_answers.py). Queries run several at
a time; each has its own process and opens the graph read-only.

The job runs eight queries at a time (one per CPU) with 96 GB. The first two human-to-human controls of method B
(jobs 3196001: 32 GB, nine at a time; 3196558: 96 GB, four at a time) had the same timings and the
same three timeouts, so the run conditions were not the cause. The cause was the form of the
rewritten queries (a variable with a FILTER where the gold query has a constant in the triple
pattern, and missing OPTIONAL lines); slm/port_query.py was corrected.

Second run of a timeout. How long a query takes also depends on the node the job lands on (B3 of
qwen3.5-27b-r2-s1: over 900 s on sc100, 223 s on scc003). A query that hit the limit is therefore
run once more, with the same text, and the second run counts if it finishes within the same 900 s.
Method C: the answerer mode does this by itself after scoring (the first run is kept in the run
file as "first_execution" and "first_score"; --no-second-run switches it off). Method B: a tagged
run with a longer limit, recorded by slm/second_run.py (the first run stays in the result file).
"""
import argparse
import glob
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import run_queries as rq  # noqa: E402
from score_answers import Scorer  # noqa: E402

TIMEOUT_S = 900
ANSWERER_OUT = os.path.join(ROOT, "results", "answerer_r2")
PORTED = os.path.join(ROOT, "results", "sparql_r2")
VS_HUMAN = os.path.join(ROOT, "results", "vs_human_r2")
QUESTIONS = ["S1", "S2", "S3", "T1", "T2", "T3", "T4", "B1", "B2", "B3", "B4", "B5"]


def execute_and_score(store_dir, qid, text, scorer, gold, timeout, csv_path=None):
    """Run one query, return (execution, score). text None = there is no query to run."""
    if text is None:
        ex = {"status": "no_query", "timeout_s": timeout}
        return ex, scorer.score(gold, None)
    out = rq.run_query(store_dir, text, timeout)
    ex = {"status": out["status"], "seconds": out.get("seconds"), "error": out.get("error"), "timeout_s": timeout,
          "kind": out.get("kind")}
    got = None
    if out["status"] == "ok" and out.get("kind") == "select":
        rows = [["" if c is None else c["v"] for c in row] for row in out["rows"]]
        ex["variables"], ex["rows"] = out["variables"], len(rows)
        got = scorer.answer(qid, out["variables"], rows)
        ex["columns_usable"] = got is not None
        if csv_path:
            rq.write_csv(csv_path, out)
    return ex, scorer.score(gold, got)


def cmd_answerer(args, store_dir, scorer):
    answerers = args.answerers or sorted(os.listdir(ANSWERER_OUT))
    todo = []
    for a in answerers:
        for path in sorted(glob.glob(os.path.join(ANSWERER_OUT, a, args.graph, "*_s[0-9].json"))):
            with open(path, encoding="utf-8") as f:
                run = json.load(f)
            if "score" not in run or args.redo:
                todo.append((path, run))
    print(f"== {len(todo)} runs to execute for {args.graph} ({answerers})", flush=True)
    golds = {q: scorer.gold(q) for q in QUESTIONS}

    def one(item, second=False):
        path, run = item
        rq_path = path[:-5] + ".rq"
        text = None
        if run.get("final_query_parses") and os.path.exists(rq_path):
            with open(rq_path, encoding="utf-8") as f:
                text = f.read()
        ex, score = execute_and_score(store_dir, run["question"], text, scorer, golds[run["question"]], args.timeout,
                                      path[:-5] + ".result.csv")
        if second:                                           # keep the first run next to the second
            run["first_execution"], run["first_score"] = run["execution"], run["score"]
        run["execution"], run["score"] = ex, score
        with open(path, "w", encoding="utf-8") as f:
            json.dump(run, f, indent=1)
        return f"{run['answerer']} {os.path.basename(path)[:-5]}: {ex['status']} {ex.get('seconds')}s rows={ex.get('rows')} " \
               f"exact={score['exact']} f1={score['f1']}" + (" (second run)" if second else "")

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for line in pool.map(one, todo):
            print(line, flush=True)

    # A query that hit the time limit is run once more, with the same text and the same limit: how long
    # a query takes depends on the node (method B showed it: B3 of qwen3.5-27b-r2-s1, over 900 s on one
    # node, 223 s on another). The second run is the one that is scored; the first stays in the file.
    if args.no_second_run:
        return
    again = []
    for a in answerers:
        for path in sorted(glob.glob(os.path.join(ANSWERER_OUT, a, args.graph, "*_s[0-9].json"))):
            with open(path, encoding="utf-8") as f:
                run = json.load(f)
            if (run.get("execution") or {}).get("status") == "timeout" and "first_execution" not in run:
                again.append((path, run))
    print(f"== {len(again)} runs of {args.graph} hit the time limit: second run", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for line in pool.map(lambda item: one(item, second=True), again):
            print(line, flush=True)


def cmd_ported(args, store_dir, scorer):
    folder = os.path.join(PORTED, "sawgraph_only" if args.sawgraph_only else args.graph)
    out_folder = os.path.join(folder, args.graph) if args.sawgraph_only else folder
    if args.tag:                                             # a trial run: results go to the work folder, not to the result files
        out_folder = os.path.join(ROOT, "results", "work_r2", "exec_trials", args.tag, args.graph)
    os.makedirs(out_folder, exist_ok=True)
    meta_path = os.path.join(folder, "port.json")           # written by slm/port_query.py: label, method per question
    meta = json.load(open(meta_path, encoding="utf-8")) if os.path.exists(meta_path) else {}
    qids = [q for q in QUESTIONS if os.path.exists(os.path.join(folder, q + ".rq")) or q in meta]

    def one(qid):
        path = os.path.join(folder, qid + ".rq")
        text = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        ex, score = execute_and_score(store_dir, qid, text, scorer, scorer.gold(qid), args.timeout,
                                      os.path.join(out_folder, qid + ".result.csv"))
        if meta.get(qid, {}).get("label") == "not expressible":
            # the plan's rule: a question the build cannot express scores 0 and stays in the count
            # (without this, "no answer" would equal the empty gold answer of B5 and score 1)
            score = {"exact": 0, "precision": 0.0, "recall": 0.0, "f1": 0.0, "n_gold": len(scorer.gold(qid)),
                     "n_returned": 0, "n_both": 0, "rule": "not expressible scores 0"}
        return qid, {**meta.get(qid, {}), "execution": ex, "score": score}

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = dict(pool.map(one, qids))
    for q in qids:
        r = results[q]
        print(f"{args.graph} {q}: {r.get('label')} {r['execution']['status']} {r['execution'].get('seconds')}s "
              f"exact={r['score']['exact']} f1={r['score']['f1']}", flush=True)
    os.makedirs(VS_HUMAN, exist_ok=True)
    out_path = os.path.join(out_folder, "vs.json") if args.tag else os.path.join(VS_HUMAN, args.graph + ".json")
    doc = json.load(open(out_path, encoding="utf-8")) if os.path.exists(out_path) else {"builder": args.graph}
    doc["B_sawgraph_only_queries" if args.sawgraph_only else "B_rewritten_gold_queries"] = {"timeout_s": args.timeout, "questions": results}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
    if args.require_exact:
        wrong = [q for q in qids if results[q]["score"]["exact"] != 1]
        print(f"== positive control for {args.graph}: " + ("every answer reproduced" if not wrong else f"NOT reproduced: {wrong}"), flush=True)
        if wrong:
            sys.exit(3)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["answerer", "ported"])
    ap.add_argument("--graph", required=True)
    ap.add_argument("--answerers", nargs="*")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--timeout", type=int, default=TIMEOUT_S)
    ap.add_argument("--redo", action="store_true", help="answerer mode: score again runs that have a score")
    ap.add_argument("--no-second-run", action="store_true",
                    help="answerer mode: do not run the queries that hit the time limit a second time")
    ap.add_argument("--require-exact", action="store_true",
                    help="ported mode: exit with code 3 unless every question is answered exactly (the human-to-human control)")
    ap.add_argument("--tag", help="ported mode: a trial run; write to results/work_r2/exec_trials/<tag>/ instead of the result files")
    ap.add_argument("--sawgraph-only", action="store_true",
                    help="ported mode: run S1-S3 from results/sparql_r2/sawgraph_only/ on this graph")
    ap.add_argument("--store-root", default=os.path.join("/tmp", os.environ.get("USER", "user") + "_kg"))
    args = ap.parse_args()
    work = os.path.join(ROOT, "results", "work_r2", args.graph, args.graph)
    store_dir, info = rq.prepare_store(args.graph, work, args.store_root)
    print(f"== store {store_dir}: {info}", flush=True)
    scorer = Scorer()
    (cmd_answerer if args.mode == "answerer" else cmd_ported)(args, store_dir, scorer)


if __name__ == "__main__":
    main()
