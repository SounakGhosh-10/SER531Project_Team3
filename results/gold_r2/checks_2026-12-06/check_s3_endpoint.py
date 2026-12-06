"""Check S3.rq (human file) against proposed/S3.rq.

    python check_s3_endpoint.py <repo root> <folder with the human query files>

1. Does each file parse in rdflib and in pyoxigraph?
2. Do both return the same rows on the live OKN facility endpoint (QLever)?
3. Do those rows equal results/gold_r2/proposed/S3.csv (computed on Sol)?
4. Does the answer agree with a count made from sawgraph_dump/facilities.csv?
"""
import csv
import sys
from pathlib import Path

import pyoxigraph
import requests
from rdflib.plugins.sparql import prepareQuery

repo = Path(sys.argv[1])
orig = (Path(sys.argv[2]) / "S3.rq").read_text(encoding="utf-8")
prop = (repo / "results/gold_r2/proposed/S3.rq").read_text(encoding="utf-8")

print("== 1. parsing")
for name, text in (("S3.rq (human)", orig), ("proposed/S3.rq", prop)):
    try:
        prepareQuery(text)
        r = "ok"
    except Exception as e:  # noqa: BLE001
        r = "ERROR " + str(e)[:120]
    try:
        list(pyoxigraph.Store().query(text))
        o = "ok"
    except Exception as e:  # noqa: BLE001
        o = "ERROR " + str(e)[:120]
    print(f"  {name:18} rdflib: {r} | pyoxigraph: {o}")

# the only difference between the two files, apart from comment lines
strip = lambda t: [l for l in t.splitlines() if l.strip() and not l.lstrip().startswith("#")]
a, b = strip(orig), strip(prop)
diff = [(x, y) for x, y in zip(a, b) if x != y]
print(f"  non-comment lines: {len(a)} and {len(b)}; lines that differ: {len(diff)}")
for x, y in diff:
    print("    human   :", x.strip())
    print("    proposed:", y.strip())

print("== 2. live endpoint https://apps.okn.us/fiokg/sparql")


def run(text):
    r = requests.post(
        "https://apps.okn.us/fiokg/sparql",
        data={"query": text},
        headers={"Accept": "application/sparql-results+json", "User-Agent": "sparql-check"},
        timeout=120,
    )
    if r.status_code != 200:
        return None, f"HTTP {r.status_code}: {r.text[:300]}"
    js = r.json()
    cols = js["head"]["vars"]
    rows = set()
    for bnd in js["results"]["bindings"]:
        rows.add(tuple(bnd.get(c, {}).get("value", "") for c in cols))
    return rows, cols


live = {}
for name, text in (("human", orig), ("proposed", prop)):
    rows, info = run(text)
    if rows is None:
        print(f"  {name}: {info}")
    else:
        live[name] = rows
        fac = {r[0] for r in rows}
        pairs = {(r[0], r[2]) for r in rows if r[2]}
        noind = fac - {p[0] for p in pairs}
        print(f"  {name}: {len(rows)} rows, {len(fac)} facilities, {len(pairs)} facility-industry pairs, {len(noind)} facilities with no industry")
if len(live) == 2:
    print("  human rows == proposed rows:", live["human"] == live["proposed"])

print("== 3. against results/gold_r2/proposed/S3.csv (Sol, pyoxigraph, base graph)")
with open(repo / "results/gold_r2/proposed/S3.csv", encoding="utf-8", newline="") as fh:
    rd = csv.reader(fh)
    next(rd)
    sol = {tuple(r) for r in rd}
print(f"  Sol file: {len(sol)} rows")
for name, rows in live.items():
    print(f"  live {name} == Sol file: {rows == sol}")
    if rows != sol:
        print("    only live:", sorted(rows - sol)[:5])
        print("    only Sol :", sorted(sol - rows)[:5])

print("== 4. against sawgraph_dump/facilities.csv (November pull)")
county = "http://stko-kwg.geog.ucsb.edu/lod/resource/administrativeRegion.USA.23011"
fac, pairs = set(), set()
with open(repo / "sawgraph_dump/facilities.csv", encoding="utf-8", newline="") as fh:
    for r in csv.DictReader(fh):
        if r["epa_pfas_facility"].strip().lower() in ("", "0", "false", "no"):
            continue
        if county not in r["county"].split("|"):
            continue
        fac.add(r["facility"])
        for n in filter(None, r["naics"].split("|")):
            pairs.add((r["facility"], n))
print(f"  CSV: {len(fac)} facilities, {len(pairs)} facility-industry pairs, {len(fac - {p[0] for p in pairs})} with no industry")
sol_fac = {r[0] for r in sol}
sol_pairs = {(r[0], r[2]) for r in sol if r[2]}
print("  same facilities as Sol file:", fac == sol_fac, "| same pairs:", pairs == sol_pairs)
