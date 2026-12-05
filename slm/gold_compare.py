"""
Compare the gold query results with the values the evaluator computes on its own.

    python slm/gold_compare.py            # prints the comparison table (Markdown)

Reads results/gold_r2/<ID>.csv (written by slm/run_queries.py from the human team's query files,
unchanged) and the "expected" block of results/metrics_r2/human.json (computed by slm/evaluate.py
from loader/tdb_pfas.csv, the crosswalk and the base graph, without the human ontology). Prints one
row per question with what agrees and what differs. It writes nothing.
"""
import csv
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOLD = os.path.join(ROOT, "results", "gold_r2")
DSSTOX = "http://w3id.org/DSSTox/v1/"


def short(iri):
    return re.split(r"[/#]", iri)[-1]


def read(qid, folder=GOLD):
    path = os.path.join(folder, qid + ".csv")
    if not os.path.exists(path):
        return None
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def crosswalk():
    """DSSTox IRI -> TDB form, the set of TDB forms, and the forms that have rows."""
    iri_form = {}
    with open(os.path.join(ROOT, "build_pack", "substance_crosswalk.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            for i in r["sawgraph_substances"].split():
                iri_form[i] = r["tdb_form"]
    with open(os.path.join(ROOT, "loader", "tdb_pfas.csv"), newline="", encoding="utf-8") as f:
        forms = {r["form_of_contaminant"] for r in csv.DictReader(f)}
    return iri_form, forms


def diff(gold, exp):
    gold, exp = set(gold), set(exp)
    if gold == exp:
        return True, f"same {len(gold)}"
    only_g, only_e = sorted(map(str, gold - exp)), sorted(map(str, exp - gold))
    return False, (f"gold {len(gold)}, evaluator {len(exp)}; only in gold: {only_g[:8]}{' ...' if len(only_g) > 8 else ''}; "
                   f"only in evaluator: {only_e[:8]}{' ...' if len(only_e) > 8 else ''}")


def compare(folder=GOLD):
    with open(os.path.join(ROOT, "results", "metrics_r2", "human.json"), encoding="utf-8") as f:
        m = json.load(f)
    exp, paths = m["expected"], m["C_traversable"]["paths"]
    iri_form, forms = crosswalk()
    out = []                                                  # (question, rows, agrees, text)

    def add(qid, rows, checks):
        ok = all(c[0] for c in checks)
        out.append((qid, len(rows), ok, "; ".join(c[1] for c in checks)))

    for qid in ("S1", "S2", "S3", "T1", "T2", "T3", "T4", "B1", "B2", "B3", "B4", "B5"):
        rows = read(qid, folder)
        if rows is None:
            out.append((qid, None, False, "no result file (the query failed or timed out; see run.json)"))
            continue
        if qid == "S1":
            n = len({r["well"] for r in rows})
            add(qid, rows, [(n == exp["S1_wells"], f"wells: gold {n}, evaluator {exp['S1_wells']}")])
        elif qid == "S2":
            n = int(float(rows[0]["distinctPFAS"])) if rows else None
            add(qid, rows, [(n == exp["S2_distinct_substances"], f"count: gold {n}, evaluator {exp['S2_distinct_substances']}")])
        elif qid == "S3":
            facs = {short(r["facility"]) for r in rows}
            pairs = {(short(r["facility"]), short(r["industry"])) for r in rows if r["industry"]}
            e_pairs = {(f, i) for f, codes in exp["S3"].items() for i in codes}
            a, b = diff(facs, exp["S3"].keys()), diff(pairs, e_pairs)
            add(qid, rows, [(a[0], "facilities: " + a[1]), (b[0], "facility and industry pairs: " + b[1])])
        elif qid in ("T1", "T4", "B1"):
            col = "processName" if qid == "B1" else "processLabel"
            a = diff({r[col] for r in rows}, exp[qid])
            add(qid, rows, [(a[0], "processes: " + a[1])])
        elif qid == "T2":
            vals = {float(r["maxRemoval"]) for r in rows}
            refs = {r["refNumber"] for r in rows}
            distinct = len({tuple(r.values()) for r in rows})
            add(qid, rows, [(vals == {float(exp["T2_value"])}, f"value: gold {sorted(vals)}, evaluator {exp['T2_value']}"),
                            (refs == set(exp["T2_refs"]), f"reference numbers: gold {sorted(refs)}, evaluator {exp['T2_refs']}"),
                            (True, f"{len(rows)} rows returned, {distinct} distinct")])
        elif qid == "T3":
            got = set()
            for r in rows:
                if r["substance"] in iri_form:
                    got.add(iri_form[r["substance"]])
                else:
                    got |= {n for n in r["substanceNames"].split(" | ") if n in forms}
            a = diff(got, exp["T3"])
            add(qid, rows, [(a[0], f"TDB compounds (from {len(rows)} substance nodes): " + a[1])])
        elif qid == "B2":
            got = {r["substance"] for r in rows}
            n_exp = exp["gw_detected_substances"] - paths["B2"]["answers"]
            with_rows = {i for i, f in iri_form.items() if f in forms}
            add(qid, rows, [(len(got) == n_exp, f"substances with no TDB row: gold {len(got)}, evaluator {n_exp} "
                             f"({exp['gw_detected_substances']} detected in groundwater minus {paths['B2']['answers']} with TDB rows)"),
                            (not (got & with_rows), f"gold substances that do have TDB rows by the crosswalk: {len(got & with_rows)}")])
        elif qid == "B3":
            a = diff({short(r["substance"]) for r in rows}, exp["B3"]["answer_no_full_scale_study"])
            add(qid, rows, [(a[0], "substances: " + a[1])])
        elif qid == "B4":
            got = {short(r["substance"]): (float(r["medianPercentRemoval"]) if r["medianPercentRemoval"] else None) for r in rows}
            want = {e["substance"]: (float(e["median"]) if e.get("median") not in (None, "") else None) for e in exp["B4"]}
            det_g = {short(r["substance"]): int(float(r["detections"])) for r in rows}
            det_e = {e["substance"]: e["detected_results"] for e in exp["B4"]}
            n_g = {short(r["substance"]): (int(float(r["n"])) if r["n"] else None) for r in rows}
            n_e = {e["substance"]: e["rows"] for e in exp["B4"]}
            add(qid, rows, [(set(got) == set(want), f"top five: {'same' if set(got) == set(want) else 'differ'}"),
                            (got == want, f"medians: gold {got}, evaluator {want}"),
                            (det_g == det_e, f"detection counts: {'same' if det_g == det_e else f'gold {det_g}, evaluator {det_e}'}"),
                            (n_g == n_e, f"rows behind each median: {'same' if n_g == n_e else f'gold {n_g}, evaluator {n_e}'}")])
        elif qid == "B5":
            if "well" not in (rows[0] if rows else {"well": None}):
                cols = list(rows[0].keys())
                add(qid, rows, [(len(rows) == 0, f"rows: gold {len(rows)} (columns {cols}), evaluator: no process qualifies")])
                continue
            wells = {short(r["well"]) for r in rows}
            e_wells = {e["well"] for e in exp["B5"]}
            checks = [(wells == e_wells, f"wells: gold {sorted(wells)}, evaluator {sorted(e_wells)}")]
            for e in exp["B5"]:
                mine = [r for r in rows if short(r["well"]) == e["well"]]
                subs = {short(r["substance"]) for r in mine}
                checks.append((subs == set(e["substances"]), f"{e['well']}: gold {len(subs)} substances, evaluator {len(e['substances'])}"))
                with_rows = [r for r in mine if short(r["substance"]) in set(e["with_tdb_rows"])]
                sets = [set(p for p in r["processes"].split(", ") if p) for r in with_rows]
                every = set.intersection(*sets) if sets else set()
                some = sum(1 for r in mine if r["processes"].strip())
                checks.append((True, f"{e['well']}: {some} of {len(mine)} substances have a process listed; processes listed for "
                                     f"every substance that has TDB rows: {sorted(every) or 'none'}"))
            checks.append((False, f"the query returns {len(rows)} rows (one per well and substance); the evaluator's answer is the "
                                  "set of processes that qualify for every substance, which is empty"))
            add(qid, rows, checks)
    return out


def table(out):
    lines = ["| Question | Rows returned | Agrees with the evaluator | Detail |", "|---|---:|---|---|"]
    for qid, n, ok, text in out:
        lines.append(f"| {qid} | {'n/a' if n is None else n} | {'yes' if ok else '**no**'} | {text} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(table(compare()))
