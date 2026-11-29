"""
Build the round 2 base graph: everything in base/maine_base.nt.gz plus the SAWGraph facility,
industry, stream and county triples that questions S3 and B3 need.

    python base/build_base_r2.py            # pull the added parts, write base/maine_base_r2.nt.gz + base/README_r2.md
    python base/build_base_r2.py --resume   # reuse parts already saved in base/parts_r2/

The round 1 file base/maine_base.nt.gz is read, never written. The added triples come straight from
the public OKN endpoints (https://apps.okn.us/<graph>/sparql, QLever) in SAWGraph's own vocabulary.
They are not reconstructed from the CSVs in sawgraph_dump/; those are used only to check counts.
The scoping patterns are the ones in sawgraph_pull.py.

As in round 1, every query is a CONSTRUCT with one output triple pattern and no OPTIONAL, split by
predicate (and, for flow paths, by HUC4 subregion). hyf:downstreamFlowPathTC is not pulled.
"""
import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import time

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PARTS = os.path.join(HERE, "parts_r2")
BASE_R1 = os.path.join(HERE, "maine_base.nt.gz")
BASE_R1_SHA256 = "3ca77a1392e2ea166f0afbeb12e08041cfef777fc74be59f48c5079639505224"   # base/README.md
OUT = os.path.join(HERE, "maine_base_r2.nt.gz")
SUMMARY = os.path.join(HERE, "base_r2_summary.json")
README = os.path.join(HERE, "README_r2.md")
DUMP = os.path.join(ROOT, "sawgraph_dump")
ENDPOINT = "https://apps.okn.us/%s/sparql"
TIMEOUT = 1800
MAX_TRIES = 5

TOWN_PREFIX = "https://datacommons.org/browser/geoId/"
ME_TOWN = TOWN_PREFIX + "23"
KWG_REGION = "http://stko-kwg.geog.ucsb.edu/lod/resource/administrativeRegion.USA."
ME_COUNTY = KWG_REGION + "23"
COUNTY_IRI_LEN = len(KWG_REGION) + 5          # ...USA.23011
S2 = "s2.level13"
MAINE_HUC4 = ["0101", "0102", "0103", "0104", "0105", "0106"]   # NHDPlus subregions that drain Maine

PREFIXES = """PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX coso: <http://w3id.org/coso/v1/contaminoso#>
PREFIX egad: <http://w3id.org/sawgraph/v1/me-egad#>
PREFIX wqp: <http://w3id.org/sawgraph/v1/us-wqp#>
PREFIX frs: <http://w3id.org/fio/v1/epa-frs#>
PREFIX fio: <http://w3id.org/fio/v1/fio#>
PREFIX nhd: <http://nhdplusv2.spatialai.org/v1/nhdplusv2#>
PREFIX hyf: <https://www.opengis.net/def/schema/hy_features/hyf/>
PREFIX kwg: <http://stko-kwg.geog.ucsb.edu/lod/ontology/>
"""

IRI_ONLY = "FILTER(isIRI(?x))"   # the endpoints also serve blank-node types (OWL restrictions)
IS_COUNTY = 'FILTER(STRSTARTS(STR(?x), "%s") && STRLEN(STR(?x)) = %d)' % (ME_COUNTY, COUNTY_IRI_LEN)
IS_S2 = 'FILTER(CONTAINS(STR(?x), "%s"))' % S2

FACILITY = ('?n a frs:FRS-Facility ; kwg:sfWithin ?cty . '
            'FILTER(STRSTARTS(STR(?cty), "%s") && STRLEN(STR(?cty)) = %d)' % (ME_COUNTY, COUNTY_IRI_LEN))
INDUSTRY = "?n a fio:Industry ; dcterms:identifier ?c ."
COUNTY = '?n kwg:hasFIPS ?f . FILTER(STRSTARTS(STR(?f), "23")) ?n a kwg:AdministrativeRegion_2 .'
WQP_POINT = ("?wo a wqp:Observation ; coso:observedAtSamplePoint ?n . ?n kwg:sfWithin ?mt . "
             'FILTER(STRSTARTS(STR(?mt), "%s"))' % ME_TOWN)


def flowpath(huc):
    return '?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "%s"))' % huc


# kind -> (graph, {source: scope pattern binding ?n}, [(short name, predicate, filter on ?x)])
PLAN = {
    "facility": ("fiokg", {"maine": FACILITY}, [
        ("rdf_type", "rdf:type", "FILTER(?x = frs:FRS-Facility || ?x = frs:EPA-PFAS-Facility)"),
        ("rdfs_label", "rdfs:label", ""),
        ("fio_ofIndustry", "fio:ofIndustry", ""),
        ("kwg_sfWithin_county", "kwg:sfWithin", IS_COUNTY),
        ("kwg_sfWithin_s2", "kwg:sfWithin", IS_S2),
    ]),
    "industry": ("fiokg", {"all": INDUSTRY}, [
        ("rdf_type", "rdf:type", IRI_ONLY),
        ("rdfs_label", "rdfs:label", ""),
        ("dcterms_identifier", "dcterms:identifier", ""),
        ("fio_subcodeOf", "fio:subcodeOf", ""),
    ]),
    "flowpath": ("hydrologykg", {"huc" + h: flowpath(h) for h in MAINE_HUC4}, [
        ("rdf_type", "rdf:type", IRI_ONLY),
        ("hyf_downstreamFlowPath", "hyf:downstreamFlowPath", ""),
        ("kwg_sfCrosses_s2", "kwg:sfCrosses", IS_S2),
    ]),
    "sample_point": ("sawgraph", {"egad": "?n a egad:EGAD-SamplePoint .", "wqp": WQP_POINT}, [
        ("kwg_sfWithin_s2", "kwg:sfWithin", IS_S2),
    ]),
    "county": ("spatialkg", {"maine": COUNTY}, [
        ("rdfs_label", "rdfs:label", ""),
    ]),
}


def queries():
    out = []
    for kind, (graph, scopes, preds) in PLAN.items():
        for short, pred, flt in preds:
            for source, scope in scopes.items():
                q = PREFIXES + "CONSTRUCT { ?n %s ?x } WHERE { %s ?n %s ?x . %s }" % (pred, scope, pred, flt)
                out.append({"name": f"{kind}.{short}.{source}", "kind": kind, "group": f"{kind}.{short}",
                            "predicate": pred, "source": source, "graph": graph, "query": q})
    return out


session = requests.Session()
session.headers["User-Agent"] = "class-project-base-graph-pull (python-requests)"
session.headers["Accept"] = "application/n-triples"
session.headers["Accept-Encoding"] = "gzip"


def run(q):
    """POST one CONSTRUCT; return the set of N-Triples lines."""
    wait = 10
    for attempt in range(1, MAX_TRIES + 1):
        try:
            r = session.post(ENDPOINT % q["graph"], data={"query": q["query"]}, timeout=TIMEOUT, stream=True)
            if r.status_code != 200:
                raise RuntimeError("HTTP %d: %s" % (r.status_code, r.text[:300]))
            lines = set()
            first = True
            for raw in r.iter_lines(decode_unicode=False):
                if not raw:
                    continue
                line = raw.decode("utf-8")
                if first and line.lstrip().startswith("{"):
                    raise RuntimeError("query error: %s" % line[:500])
                first = False
                if not line.endswith(" ."):
                    raise RuntimeError("truncated or malformed line: %r" % line[:200])
                lines.add(line)
            return lines
        except Exception as e:  # network errors, endpoint errors, truncated streams
            print("    try %d failed for %s: %s" % (attempt, q["name"], str(e)[:300]), flush=True)
            if attempt == MAX_TRIES:
                raise
            time.sleep(wait)
            wait *= 2


def read_part(name):
    with gzip.open(os.path.join(PARTS, name + ".nt.gz"), "rt", encoding="utf-8") as f:
        return [line.rstrip("\n") for line in f]


def sha256_of(path):
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            sha.update(chunk)
    return sha.hexdigest()


def iri_pairs(lines):
    """(subject, object) of N-Triples lines whose object is an IRI."""
    out = set()
    for line in lines:
        s, _, o = line[:-2].split(" ", 2)
        if o.startswith("<"):
            out.add((s[1:-1], o.strip()[1:-1]))
    return out


def subjects(lines):
    return {line.split(" ", 1)[0][1:-1] for line in lines}


def dump_csv(name):
    path = os.path.join(DUMP, name)
    if path.endswith(".gz"):
        f = io.TextIOWrapper(gzip.open(path, "rb"), encoding="utf-8", newline="")
    else:
        f = open(path, encoding="utf-8", newline="")
    with f:
        return list(csv.DictReader(f))


def checks(group_lines):
    """Compare the pulled parts with sawgraph_dump/ (counts and, where the CSV allows it, exact pairs)."""
    FRS = "http://w3id.org/fio/v1/epa-frs#"
    out = []

    def add(what, pulled, dump, note=""):
        out.append({"what": what, "base_graph": pulled, "sawgraph_dump": dump, "match": pulled == dump, "note": note})

    fac = dump_csv("facilities.csv")
    types = iri_pairs(group_lines["facility.rdf_type"])
    add("Maine facilities (subjects typed frs:FRS-Facility)",
        len({s for s, o in types if o == FRS + "FRS-Facility"}), len(fac))
    add("Facilities flagged frs:EPA-PFAS-Facility",
        len({s for s, o in types if o == FRS + "EPA-PFAS-Facility"}), sum(1 for r in fac if r["epa_pfas_facility"]))
    add("Facilities with an rdfs:label", len(subjects(group_lines["facility.rdfs_label"])),
        sum(1 for r in fac if r["name"]))
    ind_csv = {(r["facility"], i) for r in fac for i in r["naics"].split("|") if i}
    ind = iri_pairs(group_lines["facility.fio_ofIndustry"])
    add("Facility and industry pairs (fio:ofIndustry)", len(ind), len(ind_csv),
        "same pairs" if ind == ind_csv else "pair sets differ: %d only in base graph, %d only in CSV"
        % (len(ind - ind_csv), len(ind_csv - ind)))
    cty = iri_pairs(group_lines["facility.kwg_sfWithin_county"])
    cty_csv = {(r["facility"], r["county"]) for r in fac if r["county"]}
    add("Facility and county pairs", len(cty), len(cty_csv),
        "the CSV keeps one county per facility" + ("; same pairs" if cty == cty_csv else
        "; %d CSV pairs missing from the base graph" % len(cty_csv - cty)))
    s2 = iri_pairs(group_lines["facility.kwg_sfWithin_s2"])
    s2_csv = {(r["facility"], r["s2_cell"]) for r in fac if r["s2_cell"]}
    add("Facility and S2 level-13 cell pairs", len(s2), len(s2_csv),
        "same pairs" if s2 == s2_csv else "%d CSV pairs missing from the base graph" % len(s2_csv - s2))
    kpf = {s for s, o in types if o == FRS + "EPA-PFAS-Facility"} & {s for s, o in cty if o == KWG_REGION + "23011"}
    add("EPA PFAS facilities in Kennebec County (S3)", len(kpf),
        sum(1 for r in fac if r["epa_pfas_facility"] and r["county"] == KWG_REGION + "23011"))
    add("... of these, with at least one fio:ofIndustry", len(kpf & {s for s, _ in ind}),
        sum(1 for r in fac if r["epa_pfas_facility"] and r["county"] == KWG_REGION + "23011" and r["naics"]))

    naics = dump_csv("naics.csv")
    add("Industry codes (subjects with a dcterms:identifier)",
        len(subjects(group_lines["industry.dcterms_identifier"])), len(naics))
    add("Industry codes with an rdfs:label", len(subjects(group_lines["industry.rdfs_label"])),
        sum(1 for r in naics if r["label"]))
    sub = iri_pairs(group_lines["industry.fio_subcodeOf"])
    sub_csv = {(r["naics"], p) for r in naics for p in r["subcode_of"].split("|") if p}
    add("fio:subcodeOf pairs", len(sub), len(sub_csv), "same pairs" if sub == sub_csv else "pair sets differ")
    known = subjects(group_lines["industry.dcterms_identifier"])
    loose = {o for _, o in ind} - known
    out.append({"what": "Industry IRIs linked from Maine facilities that are outside the industry-code scope "
                        "(no dcterms:identifier at the endpoint)", "base_graph": len(loose), "sawgraph_dump": None,
                "match": None, "note": "they appear only as objects of fio:ofIndustry, with no label, identifier or "
                                       "fio:subcodeOf; %d facilities link to at least one"
                                       % len({s for s, o in ind if o in loose})})

    fps = dump_csv("flowpaths.csv")
    add("Maine flow paths (subjects with an rdf:type)", len(subjects(group_lines["flowpath.rdf_type"])), len(fps))
    down = iri_pairs(group_lines["flowpath.hyf_downstreamFlowPath"])
    down_csv = {(r["flowpath"], d) for r in fps for d in r["downstream"].split("|") if d}
    loops = {(s, o) for s, o in down if s == o}
    add("hyf:downstreamFlowPath edges to another flow path", len(down - loops), len(down_csv),
        ("same pairs" if (down - loops) == down_csv else "pair sets differ")
        + "; the endpoint also has %d edges from a flow path to itself, which the CSV query filtered out and "
          "the base graph keeps" % len(loops))
    cross = iri_pairs(group_lines["flowpath.kwg_sfCrosses_s2"])
    fs2 = dump_csv("flowpath_s2.csv.gz")
    cross_csv = {(r["flowpath"], r["s2_cell"]) for r in fs2 if S2 in r["s2_cell"]}
    other = sum(1 for r in fs2 if S2 not in r["s2_cell"])
    add("Flow path and S2 level-13 cell pairs (kwg:sfCrosses)", len(cross), len(cross_csv),
        ("same pairs" if cross == cross_csv else "pair sets differ")
        + "; flowpath_s2.csv.gz has %d rows in all, and the other %d are crossings of one flow path with another "
          "flow path, not with a cell (not pulled)" % (len(fs2), other))

    sps = dump_csv("sample_points.csv")
    sp = iri_pairs(group_lines["sample_point.kwg_sfWithin_s2"])
    sp_csv = {(r["sample_point"], r["s2_cell"]) for r in sps if r["s2_cell"]}
    add("Sample point and S2 level-13 cell pairs", len(sp), len(sp_csv),
        "same pairs as the s2_cell column" if sp == sp_csv else "%d CSV pairs missing from the base graph, %d extra"
        % (len(sp_csv - sp), len(sp - sp_csv)))

    regions = dump_csv("admin_regions.csv")
    lvl2 = {r["region"] for r in regions if r["level"].endswith("AdministrativeRegion_2")}
    got = subjects(group_lines["county.rdfs_label"])
    add("Maine county nodes with an rdfs:label (level 2 regions)", len(got), len(lvl2),
        ("same nodes" if got == lvl2 else "node sets differ")
        + "; 16 KnowWhereGraph county nodes and 16 Data Commons county nodes")
    return out


def write_readme(summary):
    L = []
    w = L.append
    w("# Round 2 base graph: SAWGraph Maine PFAS data plus facilities, industries, streams and counties")
    w("")
    w("`maine_base_r2.nt.gz` is the SAWGraph side of the combined graph for the twelve round 2 questions. It contains "
      "every triple of the round 1 file `maine_base.nt.gz` (see `README.md`) plus the triples that S3 and B3 need. "
      "It is built by `base/build_base_r2.py` (Slurm job `base/build_base_r2.sbatch`). The added triples come "
      "straight from the public endpoints in SAWGraph's own vocabulary. They are **not** reconstructed from the "
      "CSVs in `sawgraph_dump/`, which are used only for the checks below. The round 1 file is read and left as it is.")
    w("")
    w("| | |")
    w("|---|---|")
    w("| Sources | `https://apps.okn.us/<graph>/sparql` (QLever), graphs `fiokg`, `hydrologykg`, `sawgraph`, `spatialkg` |")
    w("| Pulled | %s (Slurm job %s) |" % (summary["pulled"], summary.get("slurm_job_id") or "none"))
    w("| Path on Sol | `%s` |" % summary["file"])
    w("| Size | %s bytes (gzip), %s distinct triples |" % (f"{summary['bytes']:,}", f"{summary['triples']:,}"))
    w("| sha256 | `%s` |" % summary["sha256"])
    w("| Round 1 file inside it | `maine_base.nt.gz`, %s triples, sha256 `%s` (as recorded in `README.md`: %s) |"
      % (f"{summary['round1_triples']:,}", summary["round1_sha256"],
         "yes" if summary["round1_sha256"] == BASE_R1_SHA256 else "NO, the file has changed"))
    w("| Added triples | %s (%s after merging duplicates with round 1) |"
      % (f"{summary['added_triples_pulled']:,}", f"{summary['added_triples_new']:,}"))
    w("| In git | No. The file is listed in `.gitignore`; rebuild it with the command below. |")
    w("")
    w("```")
    w("sbatch base/build_base_r2.sbatch        # or: python base/build_base_r2.py --resume")
    w("```")
    w("")
    w("The file is N-Triples, de-duplicated and sorted, written with a fixed gzip header, so the sha256 only "
      "changes when the endpoints' data changes.")
    w("")
    w("## What was added")
    w("")
    w("| What | Graph | Scope (from `sawgraph_pull.py`) |")
    w("|---|---|---|")
    w("| Maine facilities | `fiokg` | `frs:FRS-Facility` that is `kwg:sfWithin` a Maine county (`kwgr:administrativeRegion.USA.23xxx`) |")
    w("| Industry codes | `fiokg` | every `fio:Industry` with a `dcterms:identifier` |")
    w("| Maine flow paths | `hydrologykg` | `hyf:HY_FlowPath` whose `nhd:hasReachCode` starts with a HUC4 code that drains Maine (%s) |"
      % ", ".join(MAINE_HUC4))
    w("| Sample points | `sawgraph` | the round 1 sample points (EGAD, and WQP points in a Maine town) |")
    w("| Counties | `spatialkg` | level 2 regions (`kwg:AdministrativeRegion_2`) whose `kwg:hasFIPS` starts with 23 |")
    w("")
    w("## Added triples per predicate")
    w("")
    w("Counts are distinct triples per row, before merging with round 1.")
    w("")
    w("| Node | Predicate | Kept objects | Triples |")
    w("|---|---|---|---:|")
    kept = {"facility.rdf_type": "`frs:FRS-Facility` and `frs:EPA-PFAS-Facility` only",
            "facility.kwg_sfWithin_county": "Maine county nodes", "facility.kwg_sfWithin_s2": "S2 level-13 cells",
            "industry.rdf_type": "every IRI type", "flowpath.rdf_type": "every IRI type",
            "flowpath.kwg_sfCrosses_s2": "S2 level-13 cells", "sample_point.kwg_sfWithin_s2": "S2 level-13 cells"}
    names = {"facility": "Facilities", "industry": "Industry codes", "flowpath": "Flow paths",
             "sample_point": "Sample points", "county": "Counties"}
    for g in summary["groups"]:
        w("| %s | `%s` | %s | %s |" % (names[g["kind"]], g["predicate"], kept.get(g["group"], "all"), f"{g['triples']:,}"))
    w("| **All added** | | | **%s** |" % f"{summary['added_triples_pulled']:,}")
    w("")
    w("Notes:")
    w("")
    w("- Round 1 kept only the town link of a sample point. The S2 cell link added here is what B3 uses to place a "
      "sample point on a stream.")
    w("- `hyf:downstreamFlowPath` holds the direct edges. `hyf:downstreamFlowPathTC` (the closure, hundreds of "
      "millions of triples) is not pulled. A question that needs \"downstream, any number of steps\" follows "
      "`hyf:downstreamFlowPath` repeatedly (`hyf:downstreamFlowPath*` in SPARQL).")
    w("- At the endpoint every flow path is also `hyf:downstreamFlowPath` of itself. These self edges are part of "
      "SAWGraph's data and are kept.")
    w("- A flow path's `kwg:sfCrosses` also points at other flow paths. Only the S2 cell objects are kept.")
    w("- Facilities also carry `kwg:sfWithin` a Data Commons town. That link is not pulled: S3 defines \"in Kennebec "
      "County\" for a facility by the county node.")
    w("- S2 cell nodes have no triples of their own in this file. They occur only as objects.")
    w("")
    w("## Check against `sawgraph_dump/`")
    w("")
    w("| What | Base graph | `sawgraph_dump/` | Match | Note |")
    w("|---|---:|---:|---|---|")
    for c in summary["checks"]:
        w("| %s | %s | %s | %s | %s |" % (
            c["what"], f"{c['base_graph']:,}", "" if c["sawgraph_dump"] is None else f"{c['sawgraph_dump']:,}",
            {True: "yes", False: "**no**", None: ""}[c["match"]], c["note"]))
    w("")
    w("## Queries")
    w("")
    w("Every query is a `CONSTRUCT` with one output triple pattern and no `OPTIONAL`, sent with "
      "`Accept: application/n-triples` and `Accept-Encoding: gzip`. All share these prefixes:")
    w("")
    w("```sparql")
    w(PREFIXES.rstrip("\n"))
    w("```")
    w("")
    w("| Query | Graph | Triples | SPARQL (after the prefixes) |")
    w("|---|---|---:|---|")
    for q in summary["queries"]:
        w("| `%s` | `%s` | %s | `%s` |" % (q["name"], q["graph"], f"{q['triples']:,}",
                                           q["query"][len(PREFIXES):].replace("|", "\\|")))
    w("")
    w("The per-query results are kept in `base/parts_r2/` (not in git), and `base/base_r2_summary.json` holds these "
      "tables in machine-readable form.")
    w("")
    with open(README, "w", encoding="utf-8") as f:
        f.write("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()
    os.makedirs(PARTS, exist_ok=True)
    stats = []
    for q in queries():
        path = os.path.join(PARTS, q["name"] + ".nt.gz")
        if args.resume and os.path.exists(path):
            n = len(read_part(q["name"]))
            print("%-45s %9d triples (saved)" % (q["name"], n), flush=True)
        else:
            t0 = time.time()
            lines = run(q)
            n = len(lines)
            tmp = path + ".tmp"
            with gzip.open(tmp, "wt", encoding="utf-8") as f:
                for line in sorted(lines):
                    f.write(line + "\n")
            os.replace(tmp, path)
            print("%-45s %9d triples %6.0fs" % (q["name"], n, time.time() - t0), flush=True)
            time.sleep(1)
        stats.append(dict(q, triples=n))

    # distinct triples per (node kind, predicate) group, over its sources
    group_lines, groups = {}, []
    for s in stats:
        group_lines.setdefault(s["group"], set()).update(read_part(s["name"]))
    seen = set()
    for s in stats:
        if s["group"] not in seen:
            seen.add(s["group"])
            groups.append({"group": s["group"], "kind": s["kind"], "predicate": s["predicate"], "graph": s["graph"],
                           "triples": len(group_lines[s["group"]])})
    added = set()
    for lines in group_lines.values():
        added |= lines

    # merge with the round 1 file: de-duplicate, sort, write with a fixed gzip header
    r1_sha = sha256_of(BASE_R1)
    with gzip.open(BASE_R1, "rt", encoding="utf-8") as f:
        allt = {line.rstrip("\n") for line in f}
    n_r1 = len(allt)
    allt |= added
    tmp = OUT + ".tmp"
    with open(tmp, "wb") as raw:
        with gzip.GzipFile(filename="maine_base_r2.nt", mode="wb", fileobj=raw, mtime=0) as gz:
            for line in sorted(allt):
                gz.write(line.encode("utf-8") + b"\n")
    os.replace(tmp, OUT)

    summary = {
        "endpoints": sorted({ENDPOINT % s["graph"] for s in stats}), "pulled": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "file": OUT, "bytes": os.path.getsize(OUT), "sha256": sha256_of(OUT), "triples": len(allt),
        "round1_file": BASE_R1, "round1_sha256": r1_sha, "round1_sha256_recorded": BASE_R1_SHA256,
        "round1_triples": n_r1, "added_triples_pulled": len(added), "added_triples_new": len(allt) - n_r1,
        "groups": groups, "checks": checks(group_lines),
        "queries": [{k: s[k] for k in ("name", "kind", "predicate", "source", "graph", "query", "triples")} for s in stats],
    }
    with open(SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    write_readme(summary)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("queries",)}, indent=2))


if __name__ == "__main__":
    main()
