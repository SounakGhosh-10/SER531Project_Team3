"""
Build results/RESULTS.md from results/metrics/*.json and builds/*/run.json.

    python slm/make_results.py

Numbers only: the file reports the metrics and does not interpret them.
"""
import json
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BUILDS, ROOT, SEEDS, SIZES  # noqa: E402

RESULTS = os.path.join(ROOT, "results")
METRICS = os.path.join(RESULTS, "metrics")
QUESTIONS = ("S1", "T1", "T2", "T3", "B1", "B2")


def load(builder):
    path = os.path.join(METRICS, builder + ".json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def get(d, *keys):
    for k in keys:
        if not isinstance(d, dict) or d.get(k) is None:
            return None
        d = d[k]
    return d


def total(x):
    if x is None:
        return None
    if isinstance(x, dict):
        return sum(x.values())
    if isinstance(x, list):
        return len(x)
    return x


# column id -> (header, function of one metrics file -> value)
A_COLS = [
    ("parses", "Parses", lambda m: get(m, "A_valid", "parses")),
    ("loader_errors", "Loader errors", lambda m: get(m, "A_valid", "loader_errors")),
    ("loads", "Loads", lambda m: get(m, "A_valid", "loads")),
    ("consistent", "Consistent (HermiT)", lambda m: get(m, "A_valid", "consistent")),
    ("oops_c", "OOPS! critical", lambda m: oops(m, "Critical")),
    ("oops_i", "OOPS! important", lambda m: oops(m, "Important")),
    ("oops_m", "OOPS! minor", lambda m: oops(m, "Minor")),
    ("attempts", "Attempts used", lambda m: get(m, "A_valid", "attempts_used")),
    ("passed", "Passed loop", lambda m: None if get(m, "run", "final_status") is None else get(m, "run", "final_status") == "passed"),
    ("cls", "New classes", lambda m: get(m, "A_valid", "new_classes")),
    ("op", "New object props", lambda m: get(m, "A_valid", "new_object_properties")),
    ("dp", "New datatype props", lambda m: get(m, "A_valid", "new_datatype_properties")),
    ("ind", "New individuals", lambda m: get(m, "A_valid", "new_individuals")),
    ("reuse", "ContaminOSO terms reused", lambda m: get(m, "A_valid", "contaminoso_terms_reused")),
]
B_COLS = [
    ("r_all", "Recall overall", lambda m: get(m, "B_accurate", "recall", "spec", "overall")),
    ("r_comp", "Compound", lambda m: get(m, "B_accurate", "recall", "spec", "compound", "recall")),
    ("r_proc", "Process", lambda m: get(m, "B_accurate", "recall", "spec", "process", "recall")),
    ("r_val", "Removal value", lambda m: get(m, "B_accurate", "recall", "spec", "removal_value", "recall")),
    ("r_scale", "Scale", lambda m: get(m, "B_accurate", "recall", "spec", "scale", "recall")),
    ("r_water", "Water", lambda m: get(m, "B_accurate", "recall", "spec", "water", "recall")),
    ("r_strict", "Recall overall (outgoing edges only)", lambda m: get(m, "B_accurate", "recall", "strict", "overall")),
    ("unused", "Columns unused", lambda m: total(get(m, "B_accurate", "columns_unused")) if get(m, "B_accurate") else None),
    ("failed_dt", "Cells failed datatype", lambda m: total(get(m, "B_accurate", "cells_failed_datatype")) if get(m, "B_accurate") else None),
    ("not_in_map", "Cells not in map", lambda m: total(get(m, "B_accurate", "cells_not_in_map")) if get(m, "B_accurate") else None),
    ("two_cols", "Properties fed by 2+ columns", lambda m: get(m, "B_accurate", "mis_assignment", "properties_with_two_or_more_columns")),
    ("range", "Column/property range misfits", lambda m: get(m, "B_accurate", "mis_assignment", "column_property_range_misfits")),
]
C_COLS = []
for q in QUESTIONS:
    C_COLS.append((q + "_share", f"{q} reached", lambda m, q=q: get(m, "C_traversable", "paths", q, "share_reached")))
    C_COLS.append((q + "_hops", f"{q} median hops", lambda m, q=q: get(m, "C_traversable", "paths", q, "median_hops")))
C_COLS += [
    ("lbl_terms", "New terms with label", lambda m: get(m, "C_traversable", "labels", "share_new_terms_with_label")),
    ("cmt_terms", "New terms with comment", lambda m: get(m, "C_traversable", "labels", "share_new_terms_with_comment")),
    ("lbl_nodes", "TDB nodes with label", lambda m: get(m, "C_traversable", "labels", "share_tdb_data_nodes_with_label")),
    ("join", "Join", lambda m: get(m, "C_traversable", "join", "share")),
]
C2_COLS = []
for q in QUESTIONS:
    C2_COLS.append((q + "_share_i", f"{q} reached", lambda m, q=q: get(m, "C_traversable", "paths_instance_only", q, "share_reached")))
    C2_COLS.append((q + "_hops_i", f"{q} median hops", lambda m, q=q: get(m, "C_traversable", "paths_instance_only", q, "median_hops")))


def oops(m, level):
    o = get(m, "A_valid", "oops")
    if not o or o.get("status") != "ok":
        return None
    return sum(v for k, v in (o.get("by_importance") or {}).items() if k.lower() == level.lower())


def fmt(v):
    if v is None:
        return "n/a"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:.3f}".rstrip("0").rstrip(".") if v != int(v) else str(int(v))
    return str(v)


def agg(values):
    """Median of the seeds with the range; booleans as a count of yes."""
    vals = [v for v in values if v is not None]
    if not vals:
        return "n/a"
    if all(isinstance(v, bool) for v in vals):
        return f"{sum(vals)}/{len(vals)}"
    med, lo, hi = statistics.median(vals), min(vals), max(vals)
    out = fmt(float(med)) if isinstance(med, float) else fmt(med)
    if lo != hi:
        out += f" ({fmt(lo)}–{fmt(hi)})"
    if len(vals) < len(values):
        out += f" [n={len(vals)}]"
    return out


def table(cols, rows):
    """rows: list of (name, [cells])."""
    head = "| Builder | " + " | ".join(c[1] for c in cols) + " |"
    sep = "|---|" + "---:|" * len(cols)
    body = ["| " + name + " | " + " | ".join(cells) + " |" for name, cells in rows]
    return "\n".join([head, sep] + body)


def run_info(builder):
    path = os.path.join(BUILDS, builder, "run.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def failures(size):
    """Notable failures of one model size, with the log paths."""
    out = []
    for seed in SEEDS:
        b = f"qwen3.5-{size}-s{seed}"
        run, m = run_info(b), load(b)
        if run is None:
            out.append(f"- `{b}`: no `run.json` (the build did not run or did not finish).")
            continue
        if run.get("final_status") is None:
            out.append(f"- `{b}`: run not finished ({run.get('infrastructure_error', 'no final status')}). "
                       f"Log: `builds/{b}/log/`.")
            continue
        attempts = run.get("attempts", [])
        notes = []
        for a in attempts:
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
            fp = m.get("files_present") or {}
            missing = [n for n, ok in fp.items() if not ok]
            head += "; final files do not load (B and C not scored)"
            if missing:
                head += "; the last attempt produced no " + " and no ".join(f"`{n}`" for n in missing)
        if notes:
            out.append(head + ":\n" + "\n".join("  - " + n for n in notes))
        elif run["final_status"] != "passed":
            out.append(head + ".")
    return out or ["- No failed attempts: all three seeds passed on the first attempt."]


def main():
    human = load("human")
    per_run = {f"qwen3.5-{s}-s{seed}": load(f"qwen3.5-{s}-s{seed}") for s in SIZES for seed in SEEDS}

    def summary(cols):
        rows = [("human", [fmt(c[2](human)) if human else "not evaluated" for c in cols])]
        for s in SIZES:
            ms = [per_run[f"qwen3.5-{s}-s{seed}"] for seed in SEEDS]
            if not any(ms):
                rows.append((f"qwen3.5-{s}", ["not evaluated"] * len(cols)))
                continue
            rows.append((f"qwen3.5-{s}", [agg([c[2](m) if m else None for m in ms]) for c in cols]))
        return table(cols, rows)

    def runs(cols):
        rows = [("human", [fmt(c[2](human)) if human else "not evaluated" for c in cols])]
        for b, m in per_run.items():
            rows.append((b, [fmt(c[2](m)) if m else "not evaluated" for c in cols]))
        return table(cols, rows)

    with open(os.path.join(RESULTS, "results_header.md"), encoding="utf-8") as f:
        header = f.read()
    n_eval = sum(1 for m in per_run.values() if m)
    parts = [header.rstrip("\n"), "",
             f"_Generated {time.strftime('%Y-%m-%d %H:%M %Z')} by `slm/make_results.py`. "
             f"Model builds evaluated: {n_eval} of {len(per_run)}. Human build evaluated: {'yes' if human else 'no'}._", ""]
    if not human:
        parts += ["> **The human build has not been evaluated yet.** Once `origin/human-build` contains "
                  "`builds/human/`, run:", ">", "> ```",
                  "> cd /scratch/$USER/SER531Project/SER531Project_Team3",
                  "> git fetch origin human-build",
                  "> git worktree add /scratch/$USER/human-build origin/human-build",
                  "> sbatch slm/jobs/evaluate.sbatch human /scratch/$USER/human-build/builds/human",
                  "> # when that job has finished:",
                  "> /scratch/$USER/venvs/slm/bin/python slm/make_results.py", "> ```", ""]
    parts += ["## Summary: one row per builder", "",
              "Model rows give the median of the three seeds, with the range in brackets when the seeds differ. "
              "Yes/no metrics are counts of seeds. `[n=k]` means only k seeds had a value (the others did not load). "
              "The summary is one table, split by metric group to keep it readable.", "",
              "### A. Valid", "", summary(A_COLS), "",
              "### B. Accurate", "", summary(B_COLS), "",
              "### C. LLM-traversable (all edges, as specified)", "", summary(C_COLS), "",
              "### C, supplementary: paths without `rdf:type` edges and ontology triples", "", summary(C2_COLS), "",
              "## Every individual run", "",
              "### A. Valid", "", runs(A_COLS), "",
              "### B. Accurate", "", runs(B_COLS), "",
              "### C. LLM-traversable (all edges, as specified)", "", runs(C_COLS), "",
              "### C, supplementary: paths without `rdf:type` edges and ontology triples", "", runs(C2_COLS), "",
              "## Notable failures, by model", ""]
    for s in SIZES:
        parts += [f"### Qwen3.5-{s.upper()}", ""] + failures(s) + [""]
    parts += ["## Run facts", "",
              "| Builder | Status | Attempts | Output tokens (all attempts) | Generation seconds | Errors per attempt | Finish reasons |",
              "|---|---|---:|---:|---:|---|---|"]
    for b in per_run:
        run = run_info(b)
        if not run:
            parts.append(f"| {b} | not run | | | | | |")
            continue
        at = run.get("attempts", [])
        parts.append("| {} | {} | {} | {} | {} | {} | {} |".format(
            b, run.get("final_status") or "unfinished", len(at), sum(a.get("output_tokens") or 0 for a in at),
            round(sum(a.get("generation_seconds") or 0 for a in at)),
            ", ".join(str(len(a.get("errors", []))) for a in at), ", ".join(str(a.get("finish_reason")) for a in at)))
    out = os.path.join(RESULTS, "RESULTS.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")
    print("wrote", out)


if __name__ == "__main__":
    main()
