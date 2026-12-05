"""
Build results/COMPARISON_r2.md: every Qwen build that loads against the human build (the ground truth).

    python slm/make_comparison.py

It reads results/vs_human_r2/<builder>.json (A: slm/align.py, B: slm/exec_answers.py ported),
results/sparql_r2/<builder>/port.json and results/answerer_r2/<answerer>/<graph>/<ID>_s<seed>.json
(C: slm/run_answerer.py, scored by slm/exec_answers.py answerer). It can be run at any time: what
has not been run or scored yet is shown as missing, and the top of the file says how much is there.
Numbers only: the file reports counts and scores and does not interpret them.
"""
import glob
import json
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import make_answer_prompt as mp  # noqa: E402
from common import SEEDS, SIZES  # noqa: E402

RESULTS = os.path.join(ROOT, "results")
VS = os.path.join(RESULTS, "vs_human_r2")
PORTED = os.path.join(RESULTS, "sparql_r2")
ANSWERS = os.path.join(RESULTS, "answerer_r2")
QB = ["T1", "T2", "T3", "T4", "B1", "B2", "B3", "B4"]                 # method B, B5 apart
QC = ["S1", "S2", "S3"] + QB                                           # method C, B5 apart
ALL_Q = QC + ["B5"]
ANSWERERS = [("gemma-4-31b", "Gemma 4 31B"), ("qwen3.5-27b", "Qwen3.5-27B")]
R2 = [f"qwen3.5-{s}-r2-s{seed}" for s in SIZES for seed in SEEDS]
R1 = [f"qwen3.5-{s}-s{seed}" for s in SIZES for seed in SEEDS]


def order(graphs):
    """27B first, then 9B, 4B; round 2 before round 1."""
    def key(g):
        size = g.split("-")[1]
        return ("-r2-" not in g, {"27b": 0, "9b": 1, "4b": 2, "2b": 3}.get(size, 9), g)
    return sorted(graphs, key=key)


def jload(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def table(head, rows, left=1):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" if i < left else "---:" for i in range(len(head))) + "|"]
    return "\n".join(out + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def f2(x):
    if x is None:
        return "–"
    return "1" if x == 1 else ("0" if x == 0 else f"{x:.2f}")


def short(g):
    return "human (control)" if g == "human" else g.replace("qwen3.5-", "")


# ---------------------------------------------------------------- data
def answer_runs(answerer, graph):
    """{question: [run, ...]} for the runs that exist; a run has 'score' once it has been executed."""
    out = {q: [] for q in ALL_Q}
    for path in sorted(glob.glob(os.path.join(ANSWERS, answerer, graph, "*_s[0-9].json"))):
        run = jload(path)
        if run and run.get("question") in out:
            out[run["question"]].append(run)
    return out


def cell_counts(runs):
    scored = [r for r in runs if "score" in r]
    return sum(r["score"]["exact"] for r in scored), len(scored)


def from_second(r):
    """Method C: the run hit the time limit, and its second run finished and is the one scored."""
    return "first_execution" in r and (r.get("execution") or {}).get("status") == "ok"


def c_cell(runs):
    k, n = cell_counts(runs)
    return (f"{k}/{n}" + (" §" if any(from_second(r) for r in runs) else "")) if n else "–"


def b_results(g):
    """Method B results of one graph: the first run, with the second run in place of a first run that
    hit the time limit when the second run finished within the limit (slm/second_run.py)."""
    doc = jload(os.path.join(VS, g + ".json")) or {}
    res = (doc.get("B_rewritten_gold_queries") or {}).get("questions")
    if not res:
        return None, doc
    res = {q: dict(r) for q, r in res.items()}
    for q, s in ((doc.get("B_second_run_of_timeouts") or {}).get("questions") or {}).items():
        if s.get("counts") and (res[q].get("execution") or {}).get("status") == "timeout":
            res[q].update(execution=s["execution"], score=s["score"], second_run=True)
    return res, doc


def mean_f1(runs):
    scored = [r for r in runs if "score" in r]
    return statistics.mean(r["score"]["f1"] for r in scored) if scored else None


def too_hard(human_runs):
    """Questions the answerer gets wrong on the human graph in all three seeds."""
    hard, undecided = [], []
    for q in QC:
        k, n = cell_counts(human_runs[q])
        if n < len(SEEDS):
            undecided.append(q)
        elif k == 0:
            hard.append(q)
    return hard, undecided


# ---------------------------------------------------------------- sections
def section_a(graphs, never):
    import align
    human = align.Onto("human")
    self_a = align.align(human, human)
    hc = align.graph_content("human")
    up = human.upper()
    head = ["Builder", "Build terms", "Human terms with a counterpart (of 15)", "Build terms with a counterpart", "Recall", "Precision", "F1",
            "Same kind", "Same structure", "Same datatype", "Tied to Schema.org, Wikidata or Data Commons", "Reuse recall (TDB rows)", "Join"]
    rows = [["human (reference)", self_a["build_terms"], f"{self_a['human_terms_with_counterpart']}/15",
             f"{self_a['build_terms_with_counterpart']}/{self_a['build_terms']}", f2(self_a["recall"]), f2(self_a["precision"]), f2(self_a["f1"]),
             f"{self_a['same_kind']}/{self_a['matched_human_terms']}", f"{self_a['same_structure']}/{self_a['matched_human_terms']}",
             f"{self_a['same_datatype']}/{self_a['datatype_pairs']}",
             "yes (" + ", ".join(up["upper_level_links"]) + ")" if up["links_to_schema_org_wikidata_or_data_commons"] else "no",
             f2(hc["recall_overall"]), f2(hc["join"])]]
    detail = []
    for g in graphs:
        a = (jload(os.path.join(VS, g + ".json")) or {}).get("A_alignment")
        if not a:
            rows.append([short(g)] + ["not computed"] + [""] * (len(head) - 2))
            continue
        u, gc = a["upper_level"], a.get("graph_content") or {}
        rows.append([short(g), a["build_terms"], f"{a['human_terms_with_counterpart']}/{a['human_terms']}",
                     f"{a['build_terms_with_counterpart']}/{a['build_terms']}", f2(a["recall"]), f2(a["precision"]), f2(a["f1"]),
                     f"{a['same_kind']}/{a['matched_human_terms']}", f"{a['same_structure']}/{a['matched_human_terms']}",
                     f"{a['same_datatype']}/{a['datatype_pairs']}",
                     "yes" if u["links_to_schema_org_wikidata_or_data_commons"] else "no", f2(gc.get("recall_overall")), f2(gc.get("join"))])
        unmatched = [t for t, d in a["human_terms_detail"].items() if not d["counterparts"]]
        other_kind = [t for t, d in a["human_terms_detail"].items() if d["counterparts"] and not d.get("same_kind")]
        other_dt = [f"{t} (human {', '.join(d['datatypes']['human'])}; build {', '.join(d['datatypes']['build'])})"
                    for t, d in a["human_terms_detail"].items() if d.get("same_datatype") is False]
        detail.append([short(g), ", ".join(f"`{t}`" for t in unmatched) or "none", ", ".join(f"`{t}`" for t in other_kind) or "none",
                       "; ".join(other_dt) or "none", len(a["build_terms_without_counterpart"]), len(a["build_terms_not_used_by_the_mapping"]),
                       ", ".join(f"`{v}`" for v in u["other_outside_vocabularies_tied_to_terms"]) or "none"])
    for g in never:
        rows.append([short(g), "no graph to compare"] + [""] * (len(head) - 2))
    P = ["## A. Alignment with the human ontology", "",
         "Which classes and properties of the human ontology have a counterpart in the build, and the other way round. Two terms are "
         "counterparts when the two `mapping.json` files give them the same job: a class for the node of the same thing (a row, or a "
         "TDB column), or a property that carries the same TDB column or links the same two kinds of node. A counterpart may be a term "
         "the build reuses from SAWGraph or another vocabulary for that job (for example `coso:ofDSSToxSubstance` for the link from a row "
         "to its compound); the totals count only the terms each ontology declares itself. The human ontology has 15 "
         "terms of its own (4 classes, 4 object properties, 7 datatype properties). The three agreement columns count, among the human "
         "terms that have a counterpart, those whose counterpart has the same kind (class, object property, datatype property), the "
         "same place in the node structure, and (for datatype properties) the same datatype. The last two columns are copied from "
         "`results/metrics_r2/`: recall of TDB cells on 200 sampled rows, and the share of rows linked to the SAWGraph substance of "
         "their compound. Method and term-by-term detail: `slm/align.py`, `results/vs_human_r2/<builder>.json` (`A_alignment`).", "",
         table(head, rows), "",
         "Detail per build:", "",
         table(["Builder", "Human terms without a counterpart", "Counterpart of another kind", "Counterpart with another datatype",
                "Build terms without a counterpart", "Build terms the mapping never uses", "Other outside vocabularies tied to its terms"],
               detail, left=4), ""]
    return P


def b_cell(r):
    if r is None:
        return "pending"
    if r.get("label") == "not expressible":
        return "X"
    ex, sc = r.get("execution") or {}, r.get("score") or {}
    mark = " *" if r.get("label") == "one property short" else ""
    if any(k == "form_of_contaminant" and v.get("how") == "node" for k, v in (r.get("found") or {}).items()):
        mark += " ‡"
    hand = " (m)" if r.get("method") == "manual" else ""
    if r.get("second_run"):
        mark += " §"
    if ex.get("status") == "timeout":
        return "t/o" + mark + hand
    if ex.get("status") != "ok":
        return "err" + mark + hand
    return f2(sc.get("f1")) + mark + hand


def section_b(graphs, never):
    rows, missing, b5, again = [], [], [], []
    done = 0
    for g in ["human"] + graphs:
        res, doc = b_results(g)
        port = jload(os.path.join(PORTED, g, "port.json")) or {}
        name = "human (positive control)" if g == "human" else short(g)
        if not res:
            labels = [port.get(q, {}).get("label") for q in QB]
            rows.append([name] + [{"expressible": "pending", "one property short": "pending *", "not expressible": "X"}.get(l, "?") for l in labels]
                        + [sum(1 for l in labels if l == "expressible"), sum(1 for l in labels if l == "one property short"),
                           sum(1 for l in labels if l == "not expressible"), "pending", "pending"])
        else:
            done += g != "human"
            labels = [res[q].get("label") for q in QB]
            rows.append([name] + [b_cell(res.get(q)) for q in QB]
                        + [sum(1 for l in labels if l == "expressible"), sum(1 for l in labels if l == "one property short"),
                           sum(1 for l in labels if l == "not expressible"),
                           f"{sum(res[q]['score']['exact'] for q in QB)}/{len(QB)}", f2(statistics.mean(res[q]["score"]["f1"] for q in QB))])
            r5 = res.get("B5") or {}
            ex5 = r5.get("execution") or {}
            b5.append([name, r5.get("label"), str(ex5.get("status")) + (" §" if r5.get("second_run") else ""),
                       ex5.get("seconds") if ex5.get("seconds") is not None else "–",
                       ex5.get("rows") if ex5.get("rows") is not None else "–", (r5.get("score") or {}).get("exact")])
            first = doc["B_rewritten_gold_queries"]["questions"]
            sec = doc.get("B_second_run_of_timeouts") or {}
            for q in QB + ["B5"]:
                if (first[q].get("execution") or {}).get("status") != "timeout":
                    continue
                s = (sec.get("questions") or {}).get(q)
                if not s:
                    again.append([name, q, "–", "not finished yet", "–", "–", "–", "–", "–"])
                    continue
                again.append([name, q, f"{sec.get('first_run_host')} → {sec.get('host')}", s["execution"].get("status"),
                              s["execution"].get("seconds") if s["execution"].get("seconds") is not None else "–",
                              s["execution"].get("rows") if s["execution"].get("rows") is not None else "–",
                              s["score"]["exact"], f2(s["score"]["f1"]), "yes §" if s.get("counts") else "no, stays `t/o`"])
        for q in QB + ["B5"]:
            m = port.get(q, {})
            if m.get("missing"):
                missing.append([short(g), q, m.get("label"), "; ".join(m["missing"])])
    for g in never:
        rows.append([short(g), "no graph to compare"] + [""] * (len(QB) + 4))
    saw, saw_on = None, None
    for g in graphs:                                           # the one build S1 to S3 were run on
        saw = (jload(os.path.join(VS, g + ".json")) or {}).get("B_sawgraph_only_queries")
        if saw:
            saw_on = g
            break
    if saw:
        s_line = ("S1, S2 and S3 ask about SAWGraph only. Their gold queries use no TDB term, so the query text is the same for every build "
                  f"and nothing is rewritten. They were run once, on `{saw_on}`: "
                  + "; ".join(f"{q} {saw['questions'][q]['execution']['status']}, {saw['questions'][q]['execution'].get('rows')} rows, "
                              f"exact match {saw['questions'][q]['score']['exact']}" for q in ("S1", "S2", "S3") if q in saw["questions"])
                  + ". The SAWGraph part of the graph is the same file for every build, so the result is the same for all of them.")
    else:
        s_line = ("S1, S2 and S3 ask about SAWGraph only. Their gold queries use no TDB term, so the query text is the same for every build. "
                  "The one run (on a single build) has not finished yet.")
    P = ["## B. Rewritten gold queries", "",
         "The gold query of each question that touches the TDB data (T1 to T4, B1 to B5) is rewritten for the build by "
         "`slm/port_query.py`: every human term is replaced by the build's term that carries the same TDB column or the same link, as "
         "read from the two `mapping.json` files, and nothing else changes. The rewritten query runs on the build's graph (pyoxigraph, "
         "900 s limit) and its answer is scored against the human build's answer with `slm/answer_keys.json`. Queries: "
         "`results/sparql_r2/<builder>/<ID>.rq`; numbers: `results/vs_human_r2/<builder>.json` (`B_rewritten_gold_queries`). "
         "No query was written by hand (`results/sparql_r2/REVIEW.md`).", "",
         "Cells give the F1 of the answer (1 = the same answer set as the human build). `X` = not expressible: the build has no term "
         "for a column or link the question needs, so there is no query and the score is 0. `*` = one property short: the query runs "
         "without one condition that the build cannot express. `t/o` = the query hit the time limit, `err` = it failed; both count as "
         "no answer (0). `§` = the query hit the limit in the first run and finished within the limit in its second run (table "
         "\"Second run\" below). `‡` = the build gives its substance nodes no name, so the condition \"the compound is X\" is written as a test "
         "on the SAWGraph IRIs that the crosswalk lists for X (`results/sparql_r2/REVIEW.md`, point 3). `(m)` = written by hand (none). "
         "B5 is reported apart, below.", "",
         table(["Builder"] + QB + ["Expressible (of 8)", "One property short", "Not expressible", "Exact match (of 8)", "Mean F1 (8 questions)"], rows), "",
         s_line, ""]
    if b5:
        P += ["**B5 apart.** The human build's answer to B5 is empty (no process qualifies for every PFAS of the well), so a query that "
              "returns no rows scores 1, and so would a query that fails or times out. The status is therefore shown next to the score. "
              "A build that cannot express B5 scores 0.", "",
              table(["Builder", "Label", "Status", "Seconds", "Rows returned", "Exact match"], b5, left=3), ""]
    if again:
        P += ["**Second run of the queries that hit the time limit.** How long a query takes depends on the node the job lands on: "
              "B3 of `27b-r2-s1` hit the 900 s limit on one node and finished in 223 s on another. Every rewritten query that hit the "
              "limit was therefore run once more, with the same query text, in a job with a 7,200 s limit. The rule is the same for "
              "every build: the second run counts if it finished within the same 900 s; then its answer is scored and the cell above is "
              "marked `§`. If it needed more than 900 s again, the cell stays `t/o` and scores 0, and the row below only shows what the "
              "longer limit gave. The first run is kept in `results/vs_human_r2/<builder>.json` (`B_rewritten_gold_queries`), the "
              "second next to it (`B_second_run_of_timeouts`, written by `slm/second_run.py`).", "",
              table(["Builder", "Question", "Node: first run → second run", "Second run", "Seconds", "Rows returned",
                     "Exact match in the second run", "F1 in the second run", "Counts (within 900 s)"], again, left=4), ""]
    if missing:
        P += ["What each build is missing, as reported by the rewriting script:", "",
              table(["Builder", "Question", "Label", "Missing column or link"], missing, left=4), ""]
    return P, done, sum(1 for r in again if r[3] == "not finished yet")


def c_table(answerer, graphs, never, runs, hard, undecided):
    head = ["Graph"] + [q + (" †" if q in hard else "") for q in QC] + ["Exact runs", "Mean F1", "Exact runs, questions without †"]
    rows, rows_f1 = [], []
    for g in ["human"] + graphs:
        cells, all_runs, easy = [], [], []
        for q in QC:
            cells.append(c_cell(runs[g][q]))
            all_runs += [r for r in runs[g][q] if "score" in r]
            if q not in hard:
                easy += [r for r in runs[g][q] if "score" in r]
        rows.append([short(g)] + cells + [f"{sum(r['score']['exact'] for r in all_runs)}/{len(all_runs)}" if all_runs else "–",
                                          f2(statistics.mean(r["score"]["f1"] for r in all_runs)) if all_runs else "–",
                                          f"{sum(r['score']['exact'] for r in easy)}/{len(easy)}" if easy else "–"])
        rows_f1.append([short(g)] + [f2(mean_f1(runs[g][q])) for q in QC])
    for g in never:
        rows.append([short(g), "no graph to compare"] + [""] * (len(QC) + 2))
    return table(head, rows), table(["Graph"] + QC, rows_f1)


def facts(answerer, graphs, runs):
    every = [r for g in ["human"] + graphs for q in ALL_Q for r in runs[g][q]]
    scored = [r for r in every if "score" in r]
    st = lambda s: sum(1 for r in scored if r["execution"]["status"] == s)  # noqa: E731
    used = [r.get("attempts_used") or len(r.get("attempts", [])) for r in every]
    out_tok = [sum(a.get("output_tokens") or 0 for a in r.get("attempts", [])) for r in every]
    hit = sum(1 for r in scored if "first_execution" in r or r["execution"]["status"] == "timeout")
    return [len(every), sum(1 for r in every if r.get("final_query_parses")), sum(1 for u in used if u == 1), sum(1 for u in used if u == 2),
            sum(1 for u in used if u == 3), len(scored), st("ok"), hit, sum(1 for r in scored if from_second(r)),
            sum(1 for r in scored if "first_execution" in r and r["execution"]["status"] == "timeout"),
            sum(1 for r in scored if "first_execution" not in r and r["execution"]["status"] == "timeout"),
            st("error"), st("no_query"),
            sum(1 for r in scored if r["execution"].get("columns_usable") is False),
            round(statistics.median(out_tok)) if out_tok else "–"]


def section_c(graphs, never, runs):
    expected = (len(graphs) + 1) * len(ALL_Q) * len(SEEDS)
    P = ["## C. LLM answerer", "",
         "An LLM that has never seen the gold queries writes its own SPARQL query for each question and each graph, three times (seeds "
         "1 to 3). Its prompt holds the question with its definitions, the SAWGraph example, the prefix list and the names of the answer "
         "columns (the same text for every graph), then the build's `extension.ttl` and the triples of the same three TDB rows as the "
         "build loaded them. It gets no `mapping.json`, no gold query, no gold answer and no result. It may try up to three times; the "
         "only feedback is the parser's error message. The final query runs on the graph (900 s limit; a timeout, an error or no query "
         "counts as no answer) and is scored against the human build's answer. Primary answerer: `google/gemma-4-31B-it`; second "
         "answerer: `Qwen/Qwen3.5-27B` (`slm/answerers.json`, `slm/answerer_config.json`). The human graph is the control: it shows "
         "what the answerer can do on the ground-truth graph itself. Runs: `results/answerer_r2/<answerer>/<graph>/`.", "",
         "Cells are the number of seeds with exactly the human build's answer, out of the seeds scored so far. † marks a question that "
         "the answerer gets wrong on the human graph in all three seeds: too hard for this answerer, whatever the graph. B5 is "
         "reported apart.", "",
         "§ marks a cell with at least one seed whose query hit the 900 s limit in its first run and finished within the limit in its "
         "second run. As in method B, a query that hit the limit was run once more with the same text and the same limit, because the "
         "time a query takes depends on the node; the second run is the one scored, and the first is kept in the run file "
         "(`first_execution`, `first_score`). The counts are under \"Run facts\".", ""]
    marks = {}
    fact_rows = []
    for key, name in ANSWERERS:
        hard, undecided = too_hard(runs[key]["human"])
        marks[key] = hard
        t1, t2 = c_table(key, graphs, never, runs[key], hard, undecided)
        P += [f"### {name}: seeds with an exact match", "", t1, "",
              f"Too hard for this answerer (†): {', '.join(hard) or 'none'}."
              + (f" Not decided yet, the human-graph runs are not all scored: {', '.join(undecided)}." if undecided else ""), "",
              f"### {name}: mean F1 over the seeds", "", t2, ""]
        fact_rows.append([name, f"{facts(key, graphs, runs[key])[0]}/{expected}"] + facts(key, graphs, runs[key])[1:])
    # B5 apart
    rows = []
    for g in ["human"] + graphs:
        row = [short(g)]
        for key, _ in ANSWERERS:
            scored = [r for r in runs[key][g]["B5"] if "score" in r]
            ran_empty = sum(1 for r in scored if r["execution"]["status"] == "ok" and r["execution"].get("columns_usable") and r["execution"].get("rows") == 0)
            no_answer = sum(1 for r in scored if r["execution"]["status"] != "ok" or not r["execution"].get("columns_usable"))
            with_rows = sum(1 for r in scored if r["execution"]["status"] == "ok" and r["execution"].get("columns_usable") and r["execution"].get("rows"))
            row += [f"{sum(r['score']['exact'] for r in scored)}/{len(scored)}" if scored else "–", ran_empty, no_answer, with_rows] if scored else ["–", "–", "–", "–"]
        rows.append(row)
    P += ["### B5 apart", "",
          "The human build's answer to B5 is empty, so a run scores 1 when its query returns no rows, and also when it has no usable "
          "answer (no query, a timeout, an error, or columns that cannot be matched). The three cases are counted separately.", "",
          table(["Graph"] + [f"{n}: {c}" for _, n in ANSWERERS for c in ("exact", "query ran, no rows", "no usable answer", "returned rows")], rows), "",
          "### Run facts", "",
          table(["Answerer", "Runs made (of expected)", "Final query parses", "Used 1 attempt", "2 attempts", "3 attempts", "Runs executed and scored",
                 "Executed ok", "Hit the 900 s limit in the first run", "of these: finished in the second run §",
                 "of these: hit the limit again", "of these: second run not made yet",
                 "Error", "No query", "Columns not usable", "Median output tokens per run"], fact_rows), "",
          "\"Executed ok\" includes the runs that finished in their second run. A run that hit the limit twice counts as no answer.", "",
          "The Qwen answerer's runs were made by two jobs working through the graphs from opposite ends (3194354 and 3196667). They "
          "met on `qwen3.5-27b-s2`: eight of its runs (B3 seeds 1 to 3, B4 seeds 1 and 2, T2 seeds 1 and 2, T4 seed 1) were made by "
          "both jobs with the same prompt and seed, and the files hold the copy that finished last. For two more (B5 seeds 1 and 2) a "
          "second copy was still being generated when all 576 runs existed and the jobs were stopped (11:47 MST): the run file and "
          "its query are from the copy that finished, and the `attempt_1` files in that run's `log/` folder are from the unfinished "
          "copy.", ""]
    return P, marks


def section_side(graphs, runs):
    rows, per_q = [], []
    for g in ["human"] + graphs:
        res, _ = b_results(g)
        row = ["human (control)" if g == "human" else short(g)]
        row += [f"{sum(res[q]['score']['exact'] for q in QB)}/{len(QB)}", f2(statistics.mean(res[q]["score"]["f1"] for q in QB))] if res else ["pending", "pending"]
        cells = []
        for key, _ in ANSWERERS:
            sc = [r for q in QB for r in runs[key][g][q] if "score" in r]
            row += [f"{sum(r['score']['exact'] for r in sc)}/{len(sc)}", f2(statistics.mean(r["score"]["f1"] for r in sc))] if sc else ["–", "–"]
        for q in QB:
            parts = [("X" if res[q].get("label") == "not expressible" else str(res[q]["score"]["exact"]) + (" §" if res[q].get("second_run") else "")) if res else "…"]
            for key, _ in ANSWERERS:
                parts.append(c_cell(runs[key][g][q]))
            cells.append(" · ".join(parts))
        rows.append(row)
        per_q.append([row[0]] + cells)
    return ["## B and C side by side", "",
            "The eight questions that both methods score per build (T1 to T4, B1 to B4). B is one query per question; C is three seeds "
            "per question, so up to 24 runs per graph and answerer.", "",
            table(["Graph", "B: exact (of 8)", "B: mean F1", "C, Gemma: exact runs", "C, Gemma: mean F1", "C, Qwen answerer: exact runs", "C, Qwen answerer: mean F1"], rows), "",
            "Per question: B exact match (1, 0, or X for not expressible) · Gemma seeds exact · Qwen answerer seeds exact. "
            "§ = scored from the second run of a query that hit the time limit in its first run.", "",
            table(["Graph"] + QB, per_q), ""]


def section_27b(graphs, runs, marks):
    rows = []
    for g in ["human"] + [g for g in graphs if "-27b-" in g]:
        row = [short(g)]
        for key, _ in ANSWERERS:
            sc = [r for q in QC for r in runs[key][g][q] if "score" in r]
            row += [f"{sum(r['score']['exact'] for r in sc)}/{len(sc)}", f2(statistics.mean(r["score"]["f1"] for r in sc))] if sc else ["–", "–"]
        for q in QC:
            parts = []
            for key, _ in ANSWERERS:
                parts.append(c_cell(runs[key][g][q]))
            row.append(" · ".join(parts))
        rows.append(row)
    return ["## The two answerers on the 27B builds", "",
            "The second answerer is the model that made the 27B builds. Eleven questions (B5 apart), so up to 33 runs per graph and "
            "answerer. Per-question cells: Gemma seeds exact · Qwen answerer seeds exact.", "",
            table(["Graph", "Gemma: exact runs", "Gemma: mean F1", "Qwen answerer: exact runs", "Qwen answerer: mean F1"] + QC, rows), ""]


def main():
    loading = mp.loading_graphs()
    graphs = order([g for g in loading if g != "human"])
    never = order([b for b in R2 + R1 if b not in loading])
    runs = {key: {g: answer_runs(key, g) for g in ["human"] + graphs} for key, _ in ANSWERERS}
    A = section_a(graphs, never)
    B, b_done, b_second_pending = section_b(graphs, never)
    C, marks = section_c(graphs, never, runs)
    expected = (len(graphs) + 1) * len(ALL_Q) * len(SEEDS)
    made = {key: sum(len(runs[key][g][q]) for g in runs[key] for q in ALL_Q) for key, _ in ANSWERERS}
    scored = {key: sum(1 for g in runs[key] for q in ALL_Q for r in runs[key][g][q] if "score" in r) for key, _ in ANSWERERS}
    c_second_pending = sum(1 for key, _ in ANSWERERS for g in runs[key] for q in ALL_Q for r in runs[key][g][q]
                           if "score" in r and r["execution"]["status"] == "timeout" and "first_execution" not in r)
    complete = (b_done == len(graphs) and all(scored[k] == expected for k, _ in ANSWERERS)
                and b_second_pending == 0 and c_second_pending == 0)
    with open(os.path.join(RESULTS, "comparison_header_r2.md"), encoding="utf-8") as f:
        header = f.read().rstrip("\n")
    status = (f"_Generated {time.strftime('%Y-%m-%d %H:%M %Z')} by `slm/make_comparison.py`. Method A: {len(graphs)} of {len(graphs)} builds. "
              f"Method B: {b_done} of {len(graphs)} builds run. Method C: "
              + "; ".join(f"{name} {scored[key]} of {expected} runs scored ({made[key]} made)" for key, name in ANSWERERS)
              + f". Second runs of queries that hit the time limit still to be made: {b_second_pending} in B, {c_second_pending} in C._")
    P = [header, "", status, ""]
    if not complete:
        P += ["> **Not complete yet.** Some runs were still being made or scored when this file was generated; the line above says how "
              "many. Cells show what is there: `pending` and `–` mean not run yet, and a count like 1/2 has two seeds scored so far. "
              "Regenerate with `python slm/make_comparison.py` once the jobs listed in `PROGRESS.md` have finished.", ""]
    P += A + B + C + section_side(graphs, runs) + section_27b(graphs, runs, marks)
    P += ["## Builds with no graph to compare", "",
          f"{len(never)} of the 24 Qwen builds never loaded, so there is no graph to query and no mapping the loader accepted: "
          + ", ".join(f"`{b}`" for b in never) + ". They appear in the tables as \"no graph to compare\".", ""]
    out = os.path.join(RESULTS, "COMPARISON_r2.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(P) + "\n")
    print("wrote", out, "| complete:", complete, "| B:", b_done, "| C scored:", scored, "made:", made,
          "| second runs pending: B", b_second_pending, "C", c_second_pending)


if __name__ == "__main__":
    main()
