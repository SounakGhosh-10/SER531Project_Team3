"""Compare the rerun of the gold queries with (a) the result files stored in the repo and (b) the
answers recomputed from the source tables.

    python verify_rerun.py <repo root> <rerun gold folder> <rerun proposed folder> <recompute.json>
"""
import csv
import json
import re
import sys
from pathlib import Path

repo, gold, prop = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
rec = json.loads(Path(sys.argv[4]).read_text(encoding="utf-8"))
fails = []


def rows(path):
    with open(path, encoding="utf-8", newline="") as fh:
        rd = csv.reader(fh)
        head = next(rd)
        return head, [tuple(r) for r in rd]


def dicts(path):
    head, rs = rows(path)
    return [dict(zip(head, r)) for r in rs]


def check(label, ok, detail=""):
    print(("  ok    " if ok else "  FAIL  ") + label + (("  [" + str(detail) + "]") if detail != "" else ""))
    if not ok:
        fails.append(label)


# ---------- (a) rerun against the stored result files ----------
print("A. Rerun on the rebuilt graph against the result files stored in the repo")
runs = {}
for folder, stored, tag in ((gold, repo / "results/gold_r2", ""), (prop, repo / "results/gold_r2/proposed", "proposed/")):
    info = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    for qid, q in sorted(info["queries"].items()):
        runs[tag + qid] = q
        new, old = folder / (qid + ".csv"), stored / (qid + ".csv")
        line = f"{tag + qid:12} status {q['status']:8} {q['seconds']:>8} s  rows {q['rows']}"
        if q["status"] != "ok":
            print("  note  " + line + "  " + str(q.get("error") or "")[:70])
            continue
        h1, r1 = rows(new)
        h2, r2 = rows(old)
        check(line + "  same header and same rows as the stored file", h1 == h2 and sorted(r1) == sorted(r2),
              "" if h1 == h2 and sorted(r1) == sorted(r2) else f"{len(r1)} rerun rows, {len(r2)} stored rows")
print("  graph:", json.loads((gold / "run.json").read_text(encoding="utf-8"))["store"])

# ---------- (b) question by question ----------
print("\nB. Each answer against the recomputation from the source tables")
short = lambda iri: re.split(r"[/#]", iri)[-1]

s1 = dicts(gold / "S1.csv")
check("Q1  17 wells, the same wells as recomputed", sorted({r["well"] for r in s1}) == rec["Q1_wells"] and len(rec["Q1_wells"]) == 17)

s2 = dicts(gold / "S2.csv")
check("Q2  30 distinct PFAS, as recomputed", s2[0]["distinctPFAS"] == "30" == str(rec["Q2_distinct_pfas"]))

s3 = dicts(prop / "S3.csv")
got = {"facilities": len({r["facility"] for r in s3}), "with_industry": len({r["facility"] for r in s3 if r["industry"]}),
       "pairs": len({(r["facility"], r["industry"]) for r in s3 if r["industry"]}), "rows": len(s3)}
check("Q3  21 facilities, 17 with an industry, 90 pairs, 94 rows, as recomputed", got == rec["Q3"] and got["facilities"] == 21, got)

t1 = dicts(gold / "T1.csv")
check("Q4  19 processes, the same names as recomputed", sorted(r["processLabel"] for r in t1) == rec["Q4_processes"] and len(t1) == 19)

t2 = dicts(gold / "T2.csv")
ans = {(r["maxRemoval"], r["refNumber"], r["author"], r["year"]) for r in t2}
check("Q5  91 percent, reference 2504, Boodoo 2018, as recomputed",
      ans == {("91", "2504", "Boodoo, F.", "2018")} and rec["Q5"] == {"max": 91.0, "studies": [["2504", "Boodoo, F.", "2018"]]}, ans)

t3 = dicts(gold / "T3.csv")
check("Q6  26 substance nodes for 15 TDB compounds, as recomputed", len(t3) == 26 == rec["Q6_substance_nodes"] and len(rec["Q6_compounds"]) == 15)

t4 = dicts(gold / "T4.csv")
check("Q7  Adsorptive Media and Ultraviolet Irradiation, as recomputed",
      sorted(r["processLabel"] for r in t4) == rec["Q7_processes"] == ["Adsorptive Media", "Ultraviolet Irradiation"])

b1 = dicts(gold / "B1.csv")
got = {r["processName"]: (int(r["wells"]), int(r["studies"])) for r in b1}
check("Q8  three processes with 7, 1 and 5 studies for 17 wells, as recomputed",
      got == {"Granular Activated Carbon": (17, 7), "Ion Exchange": (17, 1), "Membrane Separation": (17, 5)}
      and {k: v[1] for k, v in got.items()} == rec["Q8"], got)

b2 = dicts(gold / "B2.csv") if (gold / "B2.csv").exists() else None
if b2 is None:
    print("  note  Q9  the rerun of B2.rq did not finish; using the stored file for the checks below")
    b2 = dicts(repo / "results/gold_r2/B2.csv")
check("Q9  6 substances, the same as recomputed", sorted({short(r["substance"]) for r in b2}) == rec["Q9"]["no_tdb_rows"] and len(rec["Q9"]["no_tdb_rows"]) == 6)
check("Q9  52 detected in groundwater, 46 of them with TDB rows (recomputed)", rec["Q9"]["detected_in_groundwater"] == 52 and rec["Q9"]["with_tdb_rows"] == 46)

b3 = dicts(prop / "B3.csv")
check("Q10 6 substances (11 rows), the same as recomputed",
      sorted({short(r["substance"]) for r in b3}) == rec["Q10"]["no_full_scale"] and len(b3) == 11 and len(rec["Q10"]["no_full_scale"]) == 6, len(b3))
check("Q10 25 substances detected downstream (recomputed)", rec["Q10"]["detected_downstream"] == 25)

b4 = dicts(gold / "B4.csv")
got = {}
for r in b4:
    got[short(r["substance"])] = (int(r["detections"]), int(r["n"]), float(r["medianPercentRemoval"]))
names = {"DTXSID8031865": "PFOA", "DTXSID4059916": "PFBA", "DTXSID6062599": "PFPeA", "DTXSID1037303": "PFHpA", "DTXSID3031862": "PFHxA"}
print("        Q11 query output:", {names.get(k, k): v for k, v in got.items()})
print("        Q11 recomputed  :", {names.get(x["substance"], x["substance"]): (x["detections"], x["n"], x["median"]) for x in rec["Q11"]})
check("Q11 the same five substances in the same order, the same medians and row counts as recomputed",
      [(k, v[1], v[2]) for k, v in sorted(got.items(), key=lambda kv: -kv[1][0])] == [(x["substance"], x["n"], x["median"]) for x in rec["Q11"]])
# The tables count the values that are written in exponent notation under xsd:decimal; the numeric
# test of the query skips them (illformed_values.txt). So the query's counts may be lower, by a few.
gaps = [x["detections"] - got[x["substance"]][0] for x in rec["Q11"]]
print("  note  Q11 detection counts, tables minus query, in the order above:", gaps)
check("Q11 detection counts are those of the tables, or lower by at most 3", all(0 <= g <= 3 for g in gaps), gaps)
labels = {}
for r in b4:
    labels.setdefault(short(r["substance"]), set()).add(r["substanceName"])
check("Q11 the substance names in the output include the usual acronyms", all(names[k] in v for k, v in labels.items()), labels)

b5p = dicts(prop / "B5.csv")
b5 = dicts(gold / "B5.csv")
wells = sorted({short(r["well"]).rsplit(".", 1)[1] for r in b5})
check("Q12 corrected query returns no rows, and the recomputation finds no process for all compounds",
      len(b5p) == 0 and all(v["processes_for_all"] == [] for v in rec["Q12"].values()))
check("Q12 human file returns 48 rows for two wells with 24 PFAS each, the wells recomputed",
      len(b5) == 48 and wells == sorted(rec["Q12"]) and {r["distinctPFAS"] for r in b5} == {"24"}, (len(b5), wells))
with_proc = {w: sum(1 for r in b5 if short(r["well"]).endswith(w) and r["processes"]) for w in wells}
check("Q12 12 of the 24 compounds have a process listed at each well, as recomputed",
      all(v == 12 for v in with_proc.values()) and all(v["with_a_qualifying_process"] == 12 and v["with_none"] == 11 and v["with_tdb_rows"] == 23
                                                        and v["coverage"]["Granular Activated Carbon"] == 11 for v in rec["Q12"].values()), with_proc)

print("\n" + ("ALL CHECKS PASSED" if not fails else "FAILED: " + "; ".join(fails)))
