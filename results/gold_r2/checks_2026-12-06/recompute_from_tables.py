"""Recompute the answers of the twelve questions from the source tables, without SPARQL and
without the ontology: sawgraph_dump/ (November pull), loader/tdb_pfas.csv and the crosswalk.

    python recompute_from_tables.py <repo root> <out json>
"""
import csv
import gzip
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

repo = Path(sys.argv[1])
d = repo / "sawgraph_dump"
csv.field_size_limit(10 ** 9)
DSS = "http://w3id.org/DSSTox/v1/"
PFOS = DSS + "DTXSID3031864"
NG_L = "http://qudt.org/vocab/unit/NanoGM-PER-L"
MT = "http://w3id.org/sawgraph/v1/me-egad#sampleMaterialType."
TOWN = "https://datacommons.org/browser/geoId/"


def read(path):
    op = gzip.open if str(path).endswith(".gz") else open
    with op(path, "rt", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def num(x):
    try:
        return float(x)
    except ValueError:
        return None


points = {r["sample_point"]: r for r in read(d / "sample_points.csv")}
samples = {r["sample"]: set(r["material_types"].split("|")) for r in read(d / "samples.csv.gz")}
obs = read(d / "observations.csv.gz")
tdb = read(repo / "loader/tdb_pfas.csv")
cw = {r["tdb_form"]: r["sawgraph_substances"].split() for r in read(repo / "build_pack/substance_crosswalk.csv")}
for r in tdb:
    r["subs"] = cw.get(r["form_of_contaminant"], [])
    r["rv"] = num(r["removal_value"])
sub_rows = defaultdict(list)            # SAWGraph substance -> its TDB rows
for r in tdb:
    for s in r["subs"]:
        sub_rows[s].append(r)
out = {}

# detections: an observation with a numeric value
det = [o for o in obs if num(o["value"]) is not None]
out["n_observations"], out["n_detections"] = len(obs), len(det)

# 1 (S1)
wells = set()
for o in det:
    p = points.get(o["sample_point"])
    if (o["dtxsid"] == PFOS and o["unit"] == NG_L and num(o["value"]) > 4.0 and p
            and p["feature_type"].endswith("featureType.PWSW") and p["town"].startswith(TOWN + "23005")):
        wells.add(o["sample_point"])
out["Q1_wells"] = sorted(wells)

# 2 (S2)
s2 = set()
for o in det:
    p = points.get(o["sample_point"])
    if o["dtxsid"] and MT + "GW" in samples.get(o["sample"], ()) and p and p["town"].startswith(TOWN + "23011"):
        s2.add(o["dtxsid"])
out["Q2_distinct_pfas"] = len(s2)

# 3 (S3)
fac = read(d / "facilities.csv")
ken = [f for f in fac if f["epa_pfas_facility"] and f["county"].endswith("administrativeRegion.USA.23011")]
pairs = {(f["facility"], n) for f in ken for n in f["naics"].split("|") if n}
out["Q3"] = {"facilities": len(ken), "with_industry": len({p[0] for p in pairs}), "pairs": len(pairs),
             "rows": len(pairs) + len(ken) - len({p[0] for p in pairs})}

# 4 (T1): processes with a row for the compound the TDB calls PFOS
out["Q4_processes"] = sorted({r["treatmentProcess"] for r in tdb if r["form_of_contaminant"] == "PFOS" and r["removal_raw"]})
out["Q4_processes_any_row"] = len({r["treatmentProcess"] for r in tdb if r["form_of_contaminant"] == "PFOS"})

# 5 (T2)
c = [r for r in tdb if r["form_of_contaminant"] == "PFOA" and r["treatmentProcess"] == "Ion Exchange"
     and r["scale"] == "Full" and r["removal_type"] == "Percent Removal" and r["rv"] is not None]
m = max(r["rv"] for r in c)
out["Q5"] = {"max": m, "studies": sorted({(r["reference_number"], r["author"], r["year"]) for r in c if r["rv"] == m})}

# 6 (T3)
out["Q6_compounds"] = sorted({r["form_of_contaminant"] for r in tdb if r["treatmentProcess"] == "Granular Activated Carbon"
                              and r["scale"] == "Full" and r["water"] == "Ground Water"})
out["Q6_substance_nodes"] = len({s for r in tdb if r["treatmentProcess"] == "Granular Activated Carbon"
                                 and r["scale"] == "Full" and r["water"] == "Ground Water"
                                 for s in (r["subs"] or ["new:" + r["form_of_contaminant"]])})

# 7 (T4): processes whose GenX rows with a known scale are all bench
by = defaultdict(set)
for r in tdb:
    if r["form_of_contaminant"] == "GenX" and r["removal_raw"] and r["scale"]:
        by[r["treatmentProcess"]].add(r["scale"])
out["Q7_processes"] = sorted(p for p, s in by.items() if s == {"Bench"})

# 8 (B1)
q8 = defaultdict(set)
for r in sub_rows[PFOS]:
    if r["scale"] == "Full" and r["removal_type"] == "Percent Removal" and r["rv"] is not None and r["rv"] >= 90:
        q8[r["treatmentProcess"]].add(r["reference_number"])
out["Q8"] = {p: len(s) for p, s in sorted(q8.items())}

# 9 (B2)
gw = {o["dtxsid"] for o in det if o["dtxsid"] and MT + "GW" in samples.get(o["sample"], ())}
out["Q9"] = {"detected_in_groundwater": len(gw), "with_tdb_rows": len([s for s in gw if sub_rows.get(s)]),
             "no_tdb_rows": sorted(s.rsplit("/", 1)[1] for s in gw if not sub_rows.get(s))}

# 10 (B3)
naics = read(d / "naics.csv")
paper = {n["naics"] for n in naics if n["naics"].endswith("#NAICS-322") or
         any(x.endswith("#NAICS-322") for x in n["subcode_of"].split("|"))}
paper.add("http://w3id.org/fio/v1/naics#NAICS-322")
fac_cells = {f["s2_cell"] for f in fac if f["s2_cell"] and set(f["naics"].split("|")) & paper}
cell_paths, path_cells = defaultdict(set), defaultdict(set)
for r in read(d / "flowpath_s2.csv.gz"):
    if "s2.level13." in r["s2_cell"]:
        cell_paths[r["s2_cell"]].add(r["flowpath"])
        path_cells[r["flowpath"]].add(r["s2_cell"])
down = {r["flowpath"]: [x for x in r["downstream"].split("|") if x] for r in read(d / "flowpaths.csv")}
todo = [p for c_ in fac_cells for p in cell_paths.get(c_, ())]
seen = set(todo)
while todo:
    for nxt in down.get(todo.pop(), ()):
        if nxt not in seen:
            seen.add(nxt)
            todo.append(nxt)
cells = {c_ for p in seen for c_ in path_cells.get(p, ())}
sw = {o["dtxsid"] for o in det if o["dtxsid"] and MT + "SW" in samples.get(o["sample"], ())
      and points.get(o["sample_point"], {}).get("s2_cell") in cells}
full = {s for s, rows in sub_rows.items() if any(r["scale"] == "Full" for r in rows)}
out["Q10"] = {"paper_facility_cells": len(fac_cells), "downstream_paths": len(seen), "detected_downstream": len(sw),
              "no_full_scale": sorted(s.rsplit("/", 1)[1] for s in sw - full)}

# 11 (B4)
cnt = defaultdict(int)
for o in det:
    p = points.get(o["sample_point"])
    if o["dtxsid"] and p and p["feature_type"].endswith("featureType.PWSW"):
        cnt[o["dtxsid"]] += 1
top = sorted(cnt.items(), key=lambda kv: -kv[1])[:6]
q11 = []
for s, n in top[:5]:
    vals = [r["rv"] for r in sub_rows.get(s, []) if r["treatmentProcess"] == "Granular Activated Carbon"
            and r["scale"] == "Full" and r["removal_type"] == "Percent Removal" and r["rv"] is not None]
    q11.append({"substance": s.rsplit("/", 1)[1], "detections": n, "n": len(vals),
                "median": statistics.median(vals) if vals else None})
out["Q11"] = q11
out["Q11_sixth"] = [top[5][0].rsplit("/", 1)[1], top[5][1]]

# 12 (B5)
per_well = defaultdict(set)
for o in det:
    p = points.get(o["sample_point"])
    if o["dtxsid"] and p and p["feature_type"].endswith("featureType.PWSW"):
        per_well[o["sample_point"]].add(o["dtxsid"])
mx = max(len(v) for v in per_well.values())
q12 = {}
for w in sorted(w for w, v in per_well.items() if len(v) == mx):
    subs = per_well[w]
    need = [s for s in subs if sub_rows.get(s)]
    ok = defaultdict(set)
    for s in need:
        for r in sub_rows[s]:
            if r["scale"] == "Full" and r["removal_type"] == "Percent Removal" and r["rv"] is not None and r["rv"] >= 90:
                ok[r["treatmentProcess"]].add(s)
    covered = {s for v in ok.values() for s in v}
    q12[w.rsplit(".", 1)[1]] = {"distinct_pfas": len(subs), "with_tdb_rows": len(need),
                                "with_a_qualifying_process": len(covered), "with_none": len(need) - len(covered),
                                "processes_for_all": sorted(p for p, v in ok.items() if len(v) == len(need)),
                                "coverage": {p: len(v) for p, v in sorted(ok.items(), key=lambda kv: -len(kv[1]))}}
out["Q12"] = q12

Path(sys.argv[2]).write_text(json.dumps(out, indent=1), encoding="utf-8")
print(json.dumps(out, indent=1))
