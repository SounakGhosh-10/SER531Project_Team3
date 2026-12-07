"""
Build the on-disk store that the graph browser (app/server.py) reads.

    python app/build_store.py                 # writes app/store/ (about 1 minute, about 2.5 GB)

One Oxigraph store holds every graph of the comparison, each part in its own named graph:

    urn:g:base                 SAWGraph Maine data (base/maine_base_r2.nt.gz), shared by all
    urn:g:contaminoso          the three ContaminOSO files, shared by all
    urn:g:extension:<id>       the ontology of one build
    urn:g:tdb:<id>             the TDB rows as loaded with that build's mapping

<id> is "human" or the name of a Qwen build that loads. A query on one build sees the union of the
two shared graphs and that build's two graphs, which is the combined graph the evaluation used.

The human build is read from submission/owl/human/ (the copies of branch human-build-v2), so this
branch is all that is needed. The base graph file is built with base/build_base.py and
base/build_base_r2.py (see README.md).
"""
import argparse
import gzip
import json
import os
import shutil
import sys
import time

import pyoxigraph as ox

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BASE_NT = os.path.join(ROOT, "base", "maine_base_r2.nt.gz")
ONTOLOGIES = [os.path.join(ROOT, "ontologies", f) for f in (
    "contaminoso__v1__contaminoso_core.ttl",
    "contaminoso__v1__contaminoso_dsstox_ext.ttl",
    "contaminoso__v1__contaminoso_materialSample_ext.ttl",
)]
G_BASE, G_COSO = "urn:g:base", "urn:g:contaminoso"


def graph_files():
    """id -> (extension.ttl, tdb_data.ttl) for the human build and every Qwen build that was compared."""
    out = {"human": (os.path.join(ROOT, "submission", "owl", "human", "human-build-v2.ttl"),
                     os.path.join(ROOT, "submission", "owl", "human", "human-build-v2_data.ttl"))}
    scored = os.path.join(ROOT, "results", "vs_human_r2")
    for name in sorted(os.listdir(scored)):
        gid = name[:-5]
        if gid == "human" or not name.endswith(".json"):
            continue
        folder = os.path.join(ROOT, "builds", gid)
        out[gid] = (os.path.join(folder, "extension.ttl"), os.path.join(folder, "tdb_data.ttl"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", default=os.path.join(HERE, "store"))
    ap.add_argument("--force", action="store_true", help="delete an existing store first")
    args = ap.parse_args()

    files = graph_files()
    missing = [p for p in [BASE_NT] + ONTOLOGIES + [f for pair in files.values() for f in pair] if not os.path.exists(p)]
    if missing:
        sys.exit("missing input files:\n  " + "\n  ".join(missing)
                 + "\n(the base graph is built with base/build_base.py and base/build_base_r2.py)")
    done = os.path.join(args.store, "store.json")
    if os.path.exists(args.store):
        if os.path.exists(done) and not args.force:
            sys.exit(f"{args.store} is already built; use --force to build it again")
        shutil.rmtree(args.store)

    t0 = time.time()
    store = ox.Store(args.store)
    print("loading the base graph ...", flush=True)
    with gzip.open(BASE_NT, "rb") as f:
        store.bulk_load(input=f, format=ox.RdfFormat.N_TRIPLES, to_graph=ox.NamedNode(G_BASE))
    for path in ONTOLOGIES:
        store.bulk_load(path=path, format=ox.RdfFormat.TURTLE, to_graph=ox.NamedNode(G_COSO))
    for gid, (ext, tdb) in files.items():
        store.bulk_load(path=ext, format=ox.RdfFormat.TURTLE, to_graph=ox.NamedNode("urn:g:extension:" + gid))
        store.bulk_load(path=tdb, format=ox.RdfFormat.TURTLE, to_graph=ox.NamedNode("urn:g:tdb:" + gid))
        print("loaded", gid, flush=True)
    store.flush()
    store.optimize()

    def count(g):
        return int(next(iter(store.query("SELECT (COUNT(*) AS ?n) WHERE { GRAPH <%s> { ?s ?p ?o } }" % g)))[0].value)

    info = {"built": time.strftime("%Y-%m-%d %H:%M:%S"), "pyoxigraph": ox.__version__, "quads": len(store),
            "shared": {"base": count(G_BASE), "contaminoso": count(G_COSO)},
            "graphs": {gid: {"extension": count("urn:g:extension:" + gid), "tdb_data": count("urn:g:tdb:" + gid)} for gid in files}}
    del store
    with open(done, "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1)
    print(json.dumps(info, indent=1))
    print("built in %.0f seconds" % (time.time() - t0))


if __name__ == "__main__":
    main()
