"""
Build the shared base graph: SAWGraph's Maine PFAS data as RDF, in SAWGraph's own vocabulary.

    python base/build_base.py            # pull everything, write base/maine_base.nt.gz + base/README.md
    python base/build_base.py --resume   # reuse parts already saved in base/parts/

Source: https://apps.okn.us/sawgraph/sparql (QLever). Scope: the same as sawgraph_dump/, i.e. all of
Maine EGAD plus Water Quality Portal (WQP) observations at sample points in a Maine town. The scoping
patterns are the ones in sawgraph_pull.py.

Every query is a CONSTRUCT with one output triple pattern and no OPTIONAL (QLever fails on CONSTRUCT
with OPTIONAL blocks), split by predicate and by source. Results are requested gzip-compressed as
N-Triples, de-duplicated, sorted and written to one gzip file with a fixed header so that re-running
on unchanged data gives identical bytes.
"""
import argparse
import gzip
import hashlib
import json
import os
import sys
import time

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
PARTS = os.path.join(HERE, "parts")
OUT = os.path.join(HERE, "maine_base.nt.gz")
ENDPOINT = "https://apps.okn.us/sawgraph/sparql"
TOWN_PREFIX = "https://datacommons.org/browser/geoId/"
ME_TOWN = TOWN_PREFIX + "23"
TIMEOUT = 1800
MAX_TRIES = 5

PREFIXES = """PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX coso: <http://w3id.org/coso/v1/contaminoso#>
PREFIX egad: <http://w3id.org/sawgraph/v1/me-egad#>
PREFIX wqp: <http://w3id.org/sawgraph/v1/us-wqp#>
PREFIX dsstox: <http://w3id.org/DSSTox/v1/>
PREFIX kwg: <http://stko-kwg.geog.ucsb.edu/lod/ontology/>
"""

WQP_MAINE = ("?wo a wqp:Observation ; coso:observedAtSamplePoint ?mp . ?mp kwg:sfWithin ?mt . "
             'FILTER(STRSTARTS(STR(?mt), "%s"))' % ME_TOWN)

# node kind -> source -> pattern that binds ?n
SCOPE = {
    "observation": {
        "egad": "?n a egad:EGAD-PFAS-Observation .",
        "wqp": "?n a wqp:Observation ; coso:observedAtSamplePoint ?mp . ?mp kwg:sfWithin ?mt . "
               'FILTER(STRSTARTS(STR(?mt), "%s"))' % ME_TOWN,
    },
    "result": {
        "egad": "?ob a egad:EGAD-PFAS-Observation ; coso:hasResult ?n .",
        "wqp": WQP_MAINE + " ?wo coso:hasResult ?n .",
    },
    "sample": {
        "egad": "?n a egad:EGAD-Sample .",
        "wqp": WQP_MAINE + " ?wo coso:analyzedSample ?n .",
    },
    "sample_point": {
        "egad": "?n a egad:EGAD-SamplePoint .",
        "wqp": "?wo a wqp:Observation ; coso:observedAtSamplePoint ?n . ?n kwg:sfWithin ?mt . "
               'FILTER(STRSTARTS(STR(?mt), "%s"))' % ME_TOWN,
    },
    "substance": {
        "all": '?n a coso:Substance . FILTER(STRSTARTS(STR(?n), "http://w3id.org/DSSTox/v1/DTXSID"))',
    },
}

# node kind -> list of (predicate, extra filter on ?x or "")
IRI_ONLY = "FILTER(isIRI(?x))"   # the endpoint also serves blank-node types (OWL restrictions)
PREDICATES = {
    "observation": [("rdf:type", IRI_ONLY), ("coso:ofDSSToxSubstance", ""), ("coso:analyzedSample", ""),
                    ("coso:observedAtSamplePoint", ""), ("coso:hasResult", "")],
    "result": [("coso:measurementValue", ""), ("coso:measurementUnit", "")],
    "sample": [("rdf:type", IRI_ONLY), ("coso:sampleOfMaterialType", ""), ("coso:fromSamplePoint", "")],
    "sample_point": [("rdf:type", IRI_ONLY), ("coso:ofFeatureType", ""),
                     ("kwg:sfWithin", 'FILTER(STRSTARTS(STR(?x), "%s"))' % TOWN_PREFIX), ("rdfs:label", "")],
    "substance": [("rdf:type", IRI_ONLY), ("rdfs:label", ""), ("skos:altLabel", ""), ("dsstox:hasCASRN", "")],
}


def queries():
    out = []
    for kind, preds in PREDICATES.items():
        for pred, flt in preds:
            for source, scope in SCOPE[kind].items():
                name = f"{kind}.{pred.replace(':', '_')}.{source}"
                q = PREFIXES + "CONSTRUCT { ?n %s ?x } WHERE { %s ?n %s ?x . %s }" % (pred, scope, pred, flt)
                out.append({"name": name, "kind": kind, "predicate": pred, "source": source, "query": q})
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
            r = session.post(ENDPOINT, data={"query": q["query"]}, timeout=TIMEOUT, stream=True)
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()
    os.makedirs(PARTS, exist_ok=True)
    stats = []
    for q in queries():
        path = os.path.join(PARTS, q["name"] + ".nt.gz")
        if args.resume and os.path.exists(path):
            with gzip.open(path, "rt", encoding="utf-8") as f:
                n = sum(1 for _ in f)
            print("%-55s %9d triples (saved)" % (q["name"], n), flush=True)
        else:
            t0 = time.time()
            lines = run(q)
            n = len(lines)
            tmp = path + ".tmp"
            with gzip.open(tmp, "wt", encoding="utf-8") as f:
                for line in sorted(lines):
                    f.write(line + "\n")
            os.replace(tmp, path)
            print("%-55s %9d triples %6.0fs" % (q["name"], n, time.time() - t0), flush=True)
            time.sleep(1)
        stats.append({k: q[k] for k in ("name", "kind", "predicate", "source", "query")} | {"triples": n})

    # merge: de-duplicate across parts, sort, write with a fixed gzip header
    allt = set()
    for s in stats:
        with gzip.open(os.path.join(PARTS, s["name"] + ".nt.gz"), "rt", encoding="utf-8") as f:
            allt.update(line.rstrip("\n") for line in f)
    tmp = OUT + ".tmp"
    with open(tmp, "wb") as raw:
        with gzip.GzipFile(filename="maine_base.nt", mode="wb", fileobj=raw, mtime=0) as gz:
            for line in sorted(allt):
                gz.write(line.encode("utf-8") + b"\n")
    os.replace(tmp, OUT)
    sha = hashlib.sha256()
    with open(OUT, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            sha.update(chunk)

    # counts of distinct subjects, to compare with sawgraph_dump/
    TYPE = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
    subjects = {"observation": set(), "sample": set(), "sample_point": set(), "substance": set()}
    for s in stats:
        if s["predicate"] == "rdf:type" and s["kind"] in subjects:
            with gzip.open(os.path.join(PARTS, s["name"] + ".nt.gz"), "rt", encoding="utf-8") as f:
                for line in f:
                    subj, pred, _ = line.split(" ", 2)
                    if pred == TYPE:
                        subjects[s["kind"]].add(subj)
    summary = {
        "endpoint": ENDPOINT, "pulled": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "file": OUT, "bytes": os.path.getsize(OUT), "sha256": sha.hexdigest(), "triples": len(allt),
        "distinct_subjects": {k: len(v) for k, v in subjects.items()}, "queries": stats,
    }
    with open(os.path.join(HERE, "base_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps({k: v for k, v in summary.items() if k != "queries"}, indent=2))


if __name__ == "__main__":
    main()
