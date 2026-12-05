"""
Build results/RESULTS_r2.md from results/metrics_r2/*.json, results/metrics/*.json and builds/*/run.json.

    python slm/make_results_r2.py

Numbers only: the file reports the metrics and does not interpret them. Round 1's results/RESULTS.md
and results/metrics/ are read, never written.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_results as mr  # noqa: E402  (round 1 column definitions and formatting)
from common import BUILDS, ROOT, SEEDS, SIZES  # noqa: E402

RESULTS = os.path.join(ROOT, "results")
METRICS_R1 = os.path.join(RESULTS, "metrics")
METRICS_R2 = os.path.join(RESULTS, "metrics_r2")
Q_FIRST = [(q, q) for q in ("S1", "T1", "T2", "T3", "B1", "B2")]
Q_ADDED = [("S2", "S2"), ("S3", "S3"), ("T4", "T4"), ("B3", "B3"), ("B3_from_substance", "B3 from substance"),
           ("B4", "B4"), ("B5", "B5")]
CONTROLS = ("S1", "S2", "S3")
get, fmt, agg, table = mr.get, mr.fmt, mr.agg, mr.table


def load(folder, builder):
    path = os.path.join(folder, builder + ".json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def run_info(builder):
    path = os.path.join(BUILDS, builder, "run.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def c_cols(questions, key):
    cols = []
    for q, label in questions:
        cols.append((q + "_share", f"{label} reached", lambda m, q=q: get(m, "C_traversable", key, q, "share_reached")))
        cols.append((q + "_hops", f"{label} median hops", lambda m, q=q: get(m, "C_traversable", key, q, "median_hops")))
    return cols


LABEL_COLS = [c for c in mr.C_COLS if c[0] in ("lbl_terms", "cmt_terms", "lbl_nodes", "join")]
C_FIRST = c_cols(Q_FIRST, "paths") + LABEL_COLS
C_ADDED = c_cols(Q_ADDED, "paths")
C2_FIRST = c_cols(Q_FIRST, "paths_instance_only")
C2_ADDED = c_cols(Q_ADDED, "paths_instance_only")
GROUPS = [("A. Valid", mr.A_COLS), ("B. Accurate", mr.B_COLS),
          ("C. LLM-traversable, the six questions of round 1 (all edges, as specified)", C_FIRST),
          ("C. LLM-traversable, the six added questions (all edges, as specified)", C_ADDED),
          ("C, supplementary: the six questions of round 1 without `rdf:type` edges and ontology triples", C2_FIRST),
          ("C, supplementary: the six added questions without `rdf:type` edges and ontology triples", C2_ADDED)]
C_GROUPS = GROUPS[2:]


def ids(pattern):
    return {s: [pattern.format(size=s, seed=seed) for seed in SEEDS] for s in SIZES}


R2 = ids("qwen3.5-{size}-r2-s{seed}")
R1 = ids("qwen3.5-{size}-s{seed}")


def summary_rows(cols, by_size, metrics, suffix=""):
    rows = []
    for s in SIZES:
        ms = [metrics.get(b) for b in by_size[s]]
        if not any(ms):
            rows.append((f"qwen3.5-{s}{suffix}", ["not evaluated"] * len(cols)))
        else:
            rows.append((f"qwen3.5-{s}{suffix}", [agg([c[2](m) if m else None for m in ms]) for c in cols]))
    return rows


def run_rows(cols, by_size, metrics):
    return [(b, [fmt(c[2](metrics[b])) if metrics.get(b) else "not evaluated" for c in cols])
            for s in SIZES for b in by_size[s]]


def outcome(builder):
    run = run_info(builder)
    if not run:
        return "not run"
    st = run.get("final_status")
    if st == "passed":
        return f"passed, attempt {run.get('attempts_used')}"
    if st == "failed_after_5":
        return "failed after 5"
    return "not finished"


def failures(builders, metrics):
    """Notable failures of some builds, with the log paths (same wording as round 1's make_results.py)."""
    out = []
    for b in builders:
        run, m = run_info(b), metrics.get(b)
        if run is None:
            out.append(f"- `{b}`: no `run.json` (the build did not run or did not finish).")
            continue
        if run.get("final_status") is None:
            out.append(f"- `{b}`: run not finished ({run.get('infrastructure_error', 'no final status')}). "
                       f"Log: `builds/{b}/log/`.")
            continue
        notes = []
        for a in run.get("attempts", []):
            k = a["attempt"]
            if a.get("finish_reason") == "length":
                if (a.get("output_tokens") or 0) < run.get("max_tokens", 0):
                    notes.append(f"attempt {k} was cut off by the {run.get('max_model_len')}-token context after "
                                 f"{a.get('output_tokens')} output tokens (the prompt with history was "
                                 f"{a.get('prompt_tokens')} tokens), so it did not get the full `max_tokens` of "
                                 f"{run.get('max_tokens')}: `builds/{b}/log/attempt_{k}_thinking.txt`")
                else:
                    where = "while still thinking" if not a.get("answer_chars") else "in the answer"
                    notes.append(f"attempt {k} hit `max_tokens` {where} ({a.get('output_tokens')} output tokens; "
                                 f"answer {a.get('answer_chars')} chars, thinking {a.get('thinking_chars')} chars): "
                                 f"`builds/{b}/log/attempt_{k}_response.txt`, `attempt_{k}_thinking.txt`")
            if a.get("errors"):
                first = a["errors"][0].replace("\n", " ").replace("|", "\\|")
                first = first[:200] + ("…" if len(first) > 200 else "")
                notes.append(f"attempt {k}: {len(a['errors'])} error(s), first: \"{first}\" "
                             f"(`builds/{b}/log/attempt_{k}_feedback.txt`)")
            status = (a.get("stages", {}).get("reason") or {}).get("status")
            if status in ("timeout", "error", "inconsistent"):
                notes.append(f"attempt {k}: HermiT status `{status}` (`builds/{b}/log/attempt_{k}_result.json`)")
        head = f"- `{b}`: **{run['final_status']}** after {run.get('attempts_used')} attempt(s)"
        if m and m.get("unloadable"):
            missing = [n for n, ok in (m.get("files_present") or {}).items() if not ok]
            head += "; final files do not load (B and C not scored)"
            if missing:
                head += "; the last attempt produced no " + " and no ".join(f"`{n}`" for n in missing)
        if notes:
            out.append(head + ":\n" + "\n".join("  - " + n for n in notes))
        elif run["final_status"] != "passed":
            out.append(head + ".")
    return out or ["- No failed attempts: all three seeds passed on the first attempt."]


def named(names, key):
    n = names.get(key)
    return f"{n} ({key})" if n else key


def expected_section(metrics):
    """The expected values of the added questions. They come from the base graph and the TDB rows, not from a build."""
    files = [m for m in metrics.values() if m and get(m, "expected", "S2_distinct_substances") is not None]
    if not files:
        return ["No build that loads has been evaluated yet, so the expected values are not available.", ""]
    e = files[0]["expected"]
    keys = ("S2_substances", "S3", "T4", "B3", "B4", "B5", "kennebec_towns")
    same = sum(1 for m in files if all(m["expected"].get(k) == e.get(k) for k in keys))
    nm = e.get("names") or {}
    L = [f"These values are computed from the base graph, `loader/tdb_pfas.csv` and the crosswalk. They do not depend "
         f"on a build: they are identical in {same} of the {len(files)} metrics files of builds that load.", ""]
    L += ["| Question | Expected value |", "|---|---|"]
    L.append(f"| S2 | {e['S2_distinct_substances']} distinct substances, in {e['kennebec_towns']} Kennebec town nodes "
             f"(the same count, {e['S2_distinct_substances_via_fromSamplePoint']}, when the sample point is taken "
             f"from the sample's `coso:fromSamplePoint`) |")
    L.append(f"| S3 | {e['S3_facilities']} facilities, {e['S3_facilities_with_industry']} of them with an industry "
             f"({e['S3_distinct_industries']} distinct industry codes) |")
    L.append("| T4 | " + ", ".join(e["T4"]) + ". Scales of the reported GenX results per process: "
             + "; ".join(f"{p}: {', '.join(sc)}" for p, sc in e["T4_scales_per_process"].items()) + " |")
    b3 = e["B3"]
    L.append(f"| B3 | {b3['paper_facilities']} facilities under NAICS 322 ({b3['paper_facilities_with_s2_cell']} with an "
             f"S2 cell, {b3['facility_cells']} cells); {b3['flow_paths_crossing_those_cells']} flow paths cross those "
             f"cells, {b3['flow_paths_with_downstream']} with everything downstream; they cross {b3['cells_crossed']} "
             f"cells holding {b3['sample_points_in_those_cells']} sample points, "
             f"{b3['sample_points_with_surface_water_detection']} of them with a surface-water detection; "
             f"{len(b3['substances_detected'])} substances detected, {len(b3['substances_with_tdb_rows'])} with TDB "
             f"rows. With no Full-scale TDB row ({len(b3['answer_no_full_scale_study'])}): "
             + ", ".join(named(nm, s) for s in b3["answer_no_full_scale_study"]) + " |")
    L.append("| B4 | " + "; ".join(
        f"{named(nm, i['substance'])}: {i['detected_results']} detected results, {i['rows']} rows, median "
        f"{i['median'] if i['median'] is not None else 'none'}" for i in e["B4"])
        + (". There is a tie at rank 5, so more than five substances are listed." if e.get("B4_tie_at_rank_5") else
           ". No tie at rank 5.") + " |")
    for w in e["B5"]:
        top = list(w.get("substances_covered_per_process", {}).items())[:3]
        L.append(f"| B5 | Well {named(nm, w['well'])}: {w['distinct_detected']} distinct detected substances, "
                 f"{len(w['with_tdb_rows'])} with TDB rows. Processes that qualify for all of them: "
                 + (", ".join(w["processes"]) if w["processes"] else "**none**")
                 + f". {len(w.get('substances_without_a_qualifying_process', []))} of the "
                 f"{len(w['with_tdb_rows'])} have no process with a Full-scale row at 90 % or more. "
                 "Most substances covered by one process: " + ", ".join(f"{p} ({n})" for p, n in top) + " |")
    L.append("")
    return L


def controls_line(metrics):
    files = {b: m for b, m in metrics.items() if m and m.get("C_traversable")}
    if not files:
        return "Controls: no build that loads has been evaluated yet."
    out = []
    for q in CONTROLS:
        vals = set()
        for m in files.values():
            for key in ("paths", "paths_instance_only"):
                vals.add((key, get(m, "C_traversable", key, q, "answers"), get(m, "C_traversable", key, q, "share_reached"),
                          get(m, "C_traversable", key, q, "median_hops")))
        per_key = {k for k, *_ in vals}
        ok = len(vals) == len(per_key)
        one = sorted(vals)[0]
        out.append(f"{q}: {'the same' if ok else '**NOT the same**'} in all {len(files)} builds that load"
                   + (f" ({one[1]} answers, reached {fmt(one[2])}, median hops {fmt(one[3])})" if ok else ""))
    return "Controls. " + "; ".join(out) + "."


def b3_long_line(metrics):
    files = {b: m for b, m in metrics.items() if m and m.get("C_traversable")}
    diff = []
    for b, m in files.items():
        for key in ("paths", "paths_instance_only"):
            a, c = get(m, "C_traversable", key, "B3"), get(m, "C_traversable", key, "B3_12hops")
            if a and c and (a.get("hops") != c.get("hops")):
                diff.append(f"`{b}` ({'all edges' if key == 'paths' else 'supplementary'}): reached "
                            f"{fmt(a.get('share_reached'))} within 6 hops, {fmt(c.get('share_reached'))} within 12 "
                            f"(median hops {fmt(c.get('median_hops'))})")
    if not files:
        return "B3 with a 12-hop limit: no build that loads has been evaluated yet."
    if not diff:
        return (f"B3 with a 12-hop limit gives the same hop counts as B3 with the 6-hop limit in all {len(files)} "
                "builds that load, in both searches.")
    return "B3 with a 12-hop limit differs from B3 with the 6-hop limit in: " + "; ".join(diff) + "."


def compare_with_round1(m1_all, m2_all):
    """Round 1 builds: are A, B and the first six questions the same in results/metrics/ and results/metrics_r2/?"""
    cols = [c for c in mr.A_COLS if not c[0].startswith("oops")] + mr.B_COLS + C_FIRST + C2_FIRST
    same, diffs, missing = 0, [], 0
    for s in SIZES:
        for b in R1[s]:
            m1, m2 = m1_all.get(b), m2_all.get(b)
            if not m1 or not m2:
                missing += 1
                continue
            d = [f"{c[1]}: {fmt(c[2](m1))} in round 1, {fmt(c[2](m2))} now" for c in cols if c[2](m1) != c[2](m2)]
            if d:
                diffs.append(f"`{b}`: " + "; ".join(d))
            else:
                same += 1
    return same, diffs, missing


def oops_line(metrics, what):
    have = {b: m for b, m in metrics.items() if m and get(m, "A_valid", "extension_parses")}
    status = {b: get(m, "A_valid", "oops", "status") for b, m in have.items()}
    ok = [b for b, st in status.items() if st == "ok"]
    failed = [b for b, m in have.items() if get(m, "A_valid", "oops", "service_error")]
    silent = [b for b, st in status.items() if st != "ok" and b not in failed]
    filled = [b for b in have if get(have[b], "A_valid", "oops_filled")]
    line = f"OOPS!, {what}: {len(ok)} of the {len(have)} builds with an `extension.ttl` that parses were scanned"
    if failed:
        line += (f"; for {len(failed)} the service answered with an error document (\"OOPS! something went wrong. "
                 "There was an unexpected error.\") instead of a scan, on every try, so their OOPS! columns read "
                 "`n/a`: " + ", ".join(f"`{b}`" for b in sorted(failed)))
    if silent:
        line += (f"; for {len(silent)} the service gave no answer, so their OOPS! columns read `n/a` "
                 "(`python slm/oops_fill.py results/metrics_r2` fills them in once the service answers): "
                 + ", ".join(f"`{b}`" for b in sorted(silent)))
    if filled:
        line += (f". {len(filled)} of these results were obtained after the evaluation, on 5 Dec 2026, by "
                 "`slm/oops_fill.py`, because the service was down (HTTP 503) on 29 Nov")
    return line + "."


def round1_zero_line(m1_all, m2_all):
    """Round 1 builds whose round 1 OOPS! result is "no pitfalls" but which the service cannot scan now."""
    zero = []
    for s in SIZES:
        for b in R1[s]:
            m1, m2 = m1_all.get(b), m2_all.get(b)
            o1 = get(m1, "A_valid", "oops") if m1 else None
            if o1 and o1.get("status") == "ok" and not o1.get("pitfalls") and get(m2, "A_valid", "oops", "service_error"):
                zero.append(b)
    same = [b for s in SIZES for b in R1[s]
            if get(m1_all.get(b) or {}, "A_valid", "oops", "status") == "ok" and get(m2_all.get(b) or {}, "A_valid", "oops", "status") == "ok"
            and get(m1_all[b], "A_valid", "oops", "by_importance") == get(m2_all[b], "A_valid", "oops", "by_importance")]
    line = (f"For {len(same)} round 1 builds the counts are the same as in `results/RESULTS.md`.")
    if zero:
        line += (" **" + ", ".join(f"`{b}`" for b in zero) + f" read 0 / 0 / 0 in `results/RESULTS.md` until "
                 "5 December 2026.** The round 1 code counted any answer without pitfalls as \"no pitfalls\", and an "
                 "error document has none. What the service answered on 12 Nov was not kept, so those round 1 zeros "
                 "cannot be confirmed; on 5 Dec the service returns the error document for all of them. On 5 December "
                 "the three rows were changed to `n/a` in `results/RESULTS.md` and in the table of "
                 "`prompts/paper_writing.md`, and the 9B and 27B medians were recomputed without them (decision of the "
                 "project owner). `results/metrics/` was left as it is, so `slm/make_results.py` would write the zeros "
                 "again and must not be run for `results/RESULTS.md`.")
    return line


def settings_line():
    keys = ("model", "model_commit", "vllm_version", "dtype", "quantization", "thinking", "sampling", "max_tokens",
            "max_model_len", "max_attempts", "validation_config", "tensor_parallel")
    same, diff, n = 0, [], 0
    for s in SIZES:
        for b1, b2 in zip(R1[s], R2[s]):
            r1, r2 = run_info(b1), run_info(b2)
            if not r1 or not r2:
                continue
            n += 1
            d = [k for k in keys if r1.get(k) != r2.get(k)]
            gpu1 = sorted({g.split(",")[0] for g in r1.get("gpu", [])})
            gpu2 = sorted({g.split(",")[0] for g in r2.get("gpu", [])})
            if gpu1 != gpu2:
                d.append("gpu")
            if d:
                diff.append(f"`{b2}`: {', '.join(d)}")
            else:
                same += 1
    line = (f"Run settings recorded in `run.json` (model commit, vLLM version, dtype, quantization, thinking, sampling, "
            f"`max_tokens`, context length, attempts, validation settings, tensor parallel, GPU model): identical to "
            f"the round 1 run of the same model and seed for {same} of {n} round 2 runs")
    return line + ("." if not diff else ". Differences: " + "; ".join(diff) + ".")


def cut_off_line():
    """Attempts that the context limit stopped before they had used the full max_tokens."""
    def cut(by):
        out = []
        for s in SIZES:
            for b in by[s]:
                run = run_info(b) or {}
                for a in run.get("attempts", []):
                    if a.get("finish_reason") == "length" and (a.get("output_tokens") or 0) < run.get("max_tokens", 0):
                        out.append(f"`{b}` attempt {a['attempt']} ({a.get('output_tokens'):,} output tokens after a "
                                   f"{a.get('prompt_tokens'):,}-token prompt)")
        return out
    c2, c1 = cut(R2), cut(R1)
    return ("**Attempts that did not get the full `max_tokens`.** When earlier answers of a run are each 32,768 tokens "
            "long, the history fills the 131,072-token context and vLLM stops the next attempt early. The settings "
            f"were left as they are (as in round 1). Round 2: {len(c2)} attempt(s)"
            + (": " + "; ".join(c2) if c2 else "") + f". Round 1: {len(c1)} attempt(s)"
            + (": " + "; ".join(c1) if c1 else "") + ". Every other attempt of every run had the full 32,768.")


def human_line(human, pointer=True):
    if not human:
        return "It has not been evaluated; see the note at the top."
    build_dir = human.get("build_dir") or ""
    commit = None
    try:
        import subprocess
        commit = subprocess.run(["git", "-C", build_dir, "log", "-1", "--format=%h (%an, %ad)", "--date=format:%d %b %Y %H:%M"],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=30).stdout.strip() or None
    except Exception:
        pass
    line = (f"It was evaluated on {human.get('evaluated')} from a separate worktree of `origin/human-build-v2`"
            + (f" at commit {commit}" if commit else "") + "; nothing was written into it."
            + (" Its metrics are in the section \"Reference build (ground truth)\"." if pointer else ""))
    o = get(human, "A_valid", "oops") or {}
    if o.get("service_error"):
        line += " OOPS! answered with the error document for it as well, so its OOPS! columns read `n/a`."
    return line


def reference_section(human, m2):
    """The human build: not ranked with the Qwen builds; the checks that it can serve as the ground truth."""
    if not human:
        return []
    A, B, C = human.get("A_valid") or {}, human.get("B_accurate") or {}, human.get("C_traversable") or {}
    rec, join = (B.get("recall") or {}), (C.get("join") or {})
    spec = rec.get("spec") or {}
    parts = ", ".join(f"{k.replace('_', ' ')} {v['found']}/{v['applicable']}" for k, v in spec.items() if isinstance(v, dict))
    hermit, oops = A.get("hermit") or {}, A.get("oops") or {}
    warn = A.get("loader_warnings") or []
    outside = sum(1 for w in warn if "outside your namespace" in w)
    reached = []
    for key, name in (("paths", "all edges"), ("paths_instance_only", "supplementary search")):
        qs = {q: v for q, v in (C.get(key) or {}).items() if v.get("answers")}
        full = [q for q, v in qs.items() if v.get("share_reached") == 1.0]
        reached.append(f"{len(full)} of the {len(qs)} searches that have answers ({name})")
    empty = sorted(q for q, v in (C.get("paths") or {}).items() if not v.get("answers"))
    rows = [
        ("`extension.ttl` and `mapping.json` parse", "yes" if A.get("parses") else "**no**"),
        ("Shared loader", f"{A.get('loader_errors')} errors, loads: {'yes' if A.get('loads') else '**no**'}; {len(warn)} warnings"
         + (f", {outside} of them \"new term outside your namespace\" (the Schema.org terms and `skos:closeMatch`)" if warn else "")),
        ("TDB triples loaded", f"{B.get('tdb_triples'):,}; nodes per mapping node: "
         + ", ".join(f"{k} {v:,}" for k, v in (B.get("nodes_per_mapping_node") or {}).items())),
        ("HermiT, ontology and all TDB data", f"{hermit.get('status')}, {len(hermit.get('unsatisfiable_classes') or [])} unsatisfiable classes "
         f"({hermit.get('input_triples'):,} triples in)"),
        ("OOPS!", "`n/a`: the service answered with its error document on every try" if oops.get("service_error") else str(oops.get("status"))),
        (f"Recall on {rec.get('sample_rows')} sampled TDB rows", f"{fmt(spec.get('overall'))} overall ({parts}); outgoing edges only: "
         f"{fmt((rec.get('strict') or {}).get('overall'))}"),
        ("Columns unused", f"{len(B.get('columns_unused') or [])}" + (": " + ", ".join(f"`{c}`" for c in B["columns_unused"]) if B.get("columns_unused") else "")),
        ("Cells failed datatype / cells not in map", f"{mr.total(B.get('cells_failed_datatype'))} / {mr.total(B.get('cells_not_in_map'))}"),
        ("Properties fed by 2+ columns / range misfits", f"{get(B, 'mis_assignment', 'properties_with_two_or_more_columns')} / "
         f"{get(B, 'mis_assignment', 'column_property_range_misfits')}"),
        ("Join to SAWGraph substances", f"{join.get('rows_linked_to_them'):,} of {join.get('rows_whose_compound_has_crosswalk_iris'):,} rows whose "
         f"compound has crosswalk IRIs are linked to them ({fmt(join.get('share'))})"),
        ("Searches in which every answer is reached", "; ".join(reached) + ". B3 is searched three ways (6 hops, 12 hops, from the substance)"
         + (f". No answers to reach: {', '.join(empty)}" if empty else "")),
    ]
    try:
        import gold_compare
        out = gold_compare.compare()
        main_rows = [r for r in out if not r[0].startswith("B5 (")]
        n_ok = sum(1 for r in main_rows if r[2])
        rows.append(("Gold queries against the evaluator's expected answers", f"{n_ok} of {len(main_rows)} agree "
                     "(`results/gold_r2/README.md`; S3 and B5 through the files in `results/gold_r2/proposed/`)"))
    except Exception as e:                                           # the gold results are not there yet
        rows.append(("Gold queries against the evaluator's expected answers", f"not available ({type(e).__name__})"))
    control = os.path.join(RESULTS, "vs_human_r2", "human.json")
    if os.path.exists(control):
        with open(control, encoding="utf-8") as f:
            qs = (json.load(f).get("B_rewritten_gold_queries") or {}).get("questions") or {}
        if qs:
            rows.append(("Positive control of the query rewriting (human build to human build)",
                         f"{sum(1 for v in qs.values() if v['score']['exact'] == 1)} of {len(qs)} gold answers reproduced exactly "
                         "(`results/vs_human_r2/human.json`)"))
    P = ["## Reference build (ground truth)", "",
         "The human build (`human-build-v2`) is the ground truth of round 2. It is not ranked with the Qwen builds, so it "
         "is not a row of the tables below. " + human_line(human, pointer=False) + " How every Qwen build compares with it is in "
         "`results/COMPARISON_r2.md`.", "",
         "### Checks that it is fit to be the ground truth", "",
         "| Check | Result |", "|---|---|"] + [f"| {a} | {b} |" for a, b in rows] + [""]
    P += ["### Its metrics, with the same columns as the tables below", ""]
    for title, cols in GROUPS:
        P += [f"**{title}**", "", table(cols, [("human (`human-build-v2`)", [fmt(c[2](human)) for c in cols])]), ""]
    return P


def prompt_tokens(builder):
    run = run_info(builder) or {}
    return get(run, "prompt_text_tokens", "text_tokens")


def main():
    m2 = {b: load(METRICS_R2, b) for s in SIZES for b in R2[s] + R1[s]}
    m1 = {b: load(METRICS_R1, b) for s in SIZES for b in R1[s]}
    human = load(METRICS_R2, "human")
    with open(os.path.join(RESULTS, "results_header_r2.md"), encoding="utf-8") as f:
        header = f.read()
    n_r2 = sum(1 for s in SIZES for b in R2[s] if m2.get(b))
    n_r1 = sum(1 for s in SIZES for b in R1[s] if m2.get(b))
    P = [header.rstrip("\n"), "",
         f"_Generated {time.strftime('%Y-%m-%d %H:%M %Z')} by `slm/make_results_r2.py`. Round 2 builds evaluated: "
         f"{n_r2} of 12. Round 1 builds evaluated on twelve questions: {n_r1} of 12. "
         f"Human build (`human-build-v2`) evaluated: {'yes' if human else 'no'}._", ""]

    if not human:
        P += ["> **The round 2 human build has not been evaluated.** `origin/human-build-v2` did not contain "
              "`builds/human/extension.ttl` and `mapping.json` when this file was generated. Once it does, run:",
              ">", "> ```",
              "> cd /scratch/$USER/SER531Project/SER531Project_Team3",
              "> git fetch origin human-build-v2",
              "> git worktree add /scratch/$USER/human-build-v2 origin/human-build-v2",
              "> sbatch slm/jobs/evaluate_r2.sbatch human /scratch/$USER/human-build-v2/builds/human",
              "> ```", ">",
              "> The job writes `results/metrics_r2/human.json` and rebuilds this file with a `human` row.", ""]

    P += reference_section(human, m2)

    # ---- loop outcomes ----
    P += ["## Loop outcomes", "",
          "| Model | Round | Seed 1 | Seed 2 | Seed 3 | Passed |", "|---|---|---|---|---|---:|"]
    for s in SIZES:
        for label, by in (("2 (twelve questions)", R2), ("1 (six questions)", R1)):
            o = [outcome(b) for b in by[s]]
            P.append(f"| Qwen3.5-{s.upper()} | {label} | " + " | ".join(o)
                     + f" | {sum(1 for x in o if x.startswith('passed'))}/3 |")
    P += [""]

    # ---- round 2 summary (the human build is not in these tables: see "Reference build") ----
    P += ["## Round 2 summary: one row per model size", "",
          "Rows give the median of the three seeds, with the range in brackets when the seeds differ. Yes/no metrics "
          "are counts of seeds. `[n=k]` means only k seeds had a value (the others did not load). The summary is one "
          "table, split by metric group to keep it readable.", ""]
    for title, cols in GROUPS:
        P += [f"### {title}", "", table(cols, summary_rows(cols, R2, m2, " (round 2)")), ""]

    P += ["## Round 2: every individual run", ""]
    for title, cols in GROUPS:
        P += [f"### {title}", "", table(cols, run_rows(cols, R2, m2)), ""]

    # ---- round 1 builds on twelve questions ----
    same, diffs, missing = compare_with_round1(m1, m2)
    P += ["## Round 1 builds on twelve questions", "",
          "The twelve round 1 builds (`builds/qwen3.5-<size>-s<seed>/`, built for six questions) scored with the round 2 "
          "evaluation and the round 2 base graph. Nothing in the builds was changed. A and B do not depend on the "
          "questions, so only C is shown; the round 1 values of A and B are in `results/RESULTS.md`.", "",
          f"Check against `results/metrics/`: for {same} of the {12 - missing} round 1 builds evaluated here, every A "
          "column (other than OOPS!), every B column and every column of the six round 1 questions has the same value "
          "as in round 1" + ("." if not diffs else ". Differences:"), ""]
    P += [f"- {d}" for d in diffs] + ([""] if diffs else [])
    for title, cols in C_GROUPS:
        P += [f"### {title}", "", table(cols, summary_rows(cols, R1, m2, " (round 1 build)") + run_rows(cols, R1, m2)), ""]

    # ---- expected values, controls ----
    P += ["## Expected values of the added questions", ""] + expected_section(m2)
    P += [controls_line(dict(m2, human=human) if human else m2), "", b3_long_line(m2), ""]

    # ---- failures ----
    P += ["## Notable failures in round 2, by model", ""]
    for s in SIZES:
        P += [f"### Qwen3.5-{s.upper()}", ""] + failures(R2[s], m2) + [""]

    # ---- run facts ----
    P += ["## Run facts, round 2", "",
          "| Builder | Status | Attempts | Output tokens (all attempts) | Generation seconds | Errors per attempt | Finish reasons |",
          "|---|---|---:|---:|---:|---|---|"]
    for s in SIZES:
        for b in R2[s]:
            run = run_info(b)
            if not run:
                P.append(f"| {b} | not run | | | | | |")
                continue
            at = run.get("attempts", [])
            P.append("| {} | {} | {} | {} | {} | {} | {} |".format(
                b, run.get("final_status") or "unfinished", len(at), sum(a.get("output_tokens") or 0 for a in at),
                round(sum(a.get("generation_seconds") or 0 for a in at)),
                ", ".join(str(len(a.get("errors", []))) for a in at), ", ".join(str(a.get("finish_reason")) for a in at)))
    P += [""]

    # ---- what changed ----
    t1, t2 = prompt_tokens(R1["9b"][0]), prompt_tokens(R2["9b"][0])
    P += ["## What changed from round 1", "",
          "- **Build package.** `build_pack/competency_questions.md` lists twelve questions (S2, S3, T4, B3, B4 and B5 "
          "are added, with their definitions); `build_pack/README.md` says \"twelve\" in two places. The other task "
          "files, the system message, the closing instruction and the feedback template are the same. "
          f"The prompt is {t2:,} tokens (round 1: {t1:,})." if t1 and t2 else
          "- **Build package.** `build_pack/competency_questions.md` lists twelve questions.",
          "- **Builder ids.** `qwen3.5-<size>-r2-s<seed>`, so the ontology IRI of a round 2 build is "
          "`http://w3id.org/sawgraph-tdb/qwen3.5-<size>-r2-s<seed>`.",
          "- " + settings_line(),
          "- " + cut_off_line(),
          "- **Base graph.** `base/maine_base_r2.nt.gz` holds every triple of the round 1 file plus 481,321 triples for "
          "Maine facilities, industry codes, flow paths, the S2 cells of sample points and county labels "
          "(`base/README_r2.md`). All twelve questions are searched on it, for round 2 and round 1 builds alike.",
          "- **Evaluation.** Six questions were added to `slm/evaluate.py` (`--round 2`). The six round 1 questions "
          "are computed by the same code. Results go to `results/metrics_r2/`; `results/metrics/` and "
          "`results/RESULTS.md` are as round 1 left them.",
          "- " + oops_line({b: m2.get(b) for s in SIZES for b in R2[s]}, "round 2 builds"),
          "- " + oops_line({b: m2.get(b) for s in SIZES for b in R1[s]}, "round 1 builds re-scored here")
          + " " + round1_zero_line(m1, m2),
          "- **Human build.** Round 1 had two separate human builds (`human-build`, `human-build-sairaj`). Round 2 has "
          "one merged build on `human-build-v2`, which is the ground truth. " + human_line(human),
          ""]
    out = os.path.join(RESULTS, "RESULTS_r2.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(P) + "\n")
    print("wrote", out)


if __name__ == "__main__":
    main()
