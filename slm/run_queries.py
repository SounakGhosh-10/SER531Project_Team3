"""
Run SPARQL query files over the combined graph of one build, each query in its own process with a
timeout.

    python slm/run_queries.py --graph human --queries /scratch/$USER/human-build-v2/builds/human/queries \
        --out results/gold_r2

The combined graph is loaded the way slm/evaluate.py loads it in round 2: base/maine_base_r2.nt.gz,
the three ContaminOSO files, and the build's extension.ttl and tdb_data.ttl as the shared loader wrote
them (results/work_r2/<graph>/<graph>/). It goes into an on-disk pyoxigraph store under /tmp, and a
query sees the union of the four graphs. For every query file <ID>.rq this writes <out>/<ID>.csv (the
result set) and <out>/<ID>.json (status, seconds, and every result term with its kind and datatype),
and <out>/run.json (one line per query). A timeout or an error is recorded as such. Query files are
read and never changed.
"""
import argparse
import csv
import glob
import gzip
import hashlib
import json
import multiprocessing as mp
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEFAULT_TIMEOUT = 600


def _prepare_base(base_dir):
    """Base graph and ContaminOSO into an on-disk store (once per job)."""
    sys.path.insert(0, HERE)
    import pyoxigraph as ox
    import evaluate as ev
    import validate
    t = time.time()
    s = ox.Store(base_dir)
    with gzip.open(ev.BASE_NT_R2, "rb") as f:
        s.bulk_load(input=f, format=ox.RdfFormat.N_TRIPLES, to_graph=ox.NamedNode(ev.G_BASE))
    for path in validate.ONTOLOGIES:
        s.bulk_load(path=path, format=ox.RdfFormat.TURTLE, to_graph=ox.NamedNode(ev.G_COSO))
    s.flush()
    n = len(s)
    del s
    with open(os.path.join(base_dir, ".complete"), "w") as f:
        json.dump({"quads": n, "seconds": round(time.time() - t, 1)}, f)


def _prepare_graph(graph_dir, work):
    """Add one build's extension and TDB data to a copy of the base store."""
    sys.path.insert(0, HERE)
    import pyoxigraph as ox
    import evaluate as ev
    t = time.time()
    s = ox.Store(graph_dir)
    s.bulk_load(path=os.path.join(work, "extension.ttl"), format=ox.RdfFormat.TURTLE, to_graph=ox.NamedNode(ev.G_EXT))
    s.bulk_load(path=os.path.join(work, "tdb_data.ttl"), format=ox.RdfFormat.TURTLE, to_graph=ox.NamedNode(ev.G_TDB))
    s.flush()
    counts = {}
    for name, g in (("base", ev.G_BASE), ("contaminoso", ev.G_COSO), ("extension", ev.G_EXT), ("tdb_data", ev.G_TDB)):
        r = s.query(f"SELECT (COUNT(*) AS ?n) WHERE {{ GRAPH <{g}> {{ ?s ?p ?o }} }}")
        counts[name] = int(next(iter(r))[0].value)
    n = len(s)
    del s
    with open(os.path.join(graph_dir, ".complete"), "w") as f:
        json.dump({"quads": n, "per_graph": counts, "seconds": round(time.time() - t, 1)}, f)


def _in_child(fn, *args):
    ctx = mp.get_context("spawn")
    p = ctx.Process(target=fn, args=args)
    p.start()
    p.join()
    if p.exitcode != 0:
        raise SystemExit(f"{fn.__name__} failed with exit code {p.exitcode}")


def prepare_store(graph, work, store_root):
    """Return the on-disk store of one graph, building it if it is not there yet."""
    base_dir = os.path.join(store_root, "_base_r2")
    graph_dir = os.path.join(store_root, graph)
    os.makedirs(store_root, exist_ok=True)
    if not os.path.exists(os.path.join(base_dir, ".complete")):
        _in_child(_prepare_base, base_dir)
    if not os.path.exists(os.path.join(graph_dir, ".complete")):
        if os.path.exists(graph_dir):
            raise SystemExit(f"{graph_dir} exists but is not complete; use another --store-root")
        shutil.copytree(base_dir, graph_dir, ignore=shutil.ignore_patterns(".complete"))
        _in_child(_prepare_graph, graph_dir, work)
    with open(os.path.join(graph_dir, ".complete")) as f:
        return graph_dir, json.load(f)


def _term(t):
    import pyoxigraph as ox
    if t is None:
        return None
    if isinstance(t, ox.NamedNode):
        return {"t": "iri", "v": t.value}
    if isinstance(t, ox.BlankNode):
        return {"t": "bnode", "v": t.value}
    if isinstance(t, ox.Literal):
        return {"t": "literal", "v": t.value, "dt": t.datatype.value, "lang": t.language}
    return {"t": "other", "v": str(t)}


def _run(store_dir, text, conn):
    t = time.time()
    try:
        import pyoxigraph as ox
        try:
            s = ox.Store.read_only(store_dir)
        except Exception:
            s = ox.Store(store_dir)
        t = time.time()
        r = s.query(text, use_default_graph_as_union=True)
        if isinstance(r, ox.QuerySolutions):
            names = [v.value for v in r.variables]
            rows = [[_term(sol[n]) for n in names] for sol in r]
            out = {"status": "ok", "kind": "select", "variables": names, "rows": rows}
        elif isinstance(r, ox.QueryBoolean):
            out = {"status": "ok", "kind": "ask", "boolean": bool(r)}
        else:
            out = {"status": "ok", "kind": "graph", "triples": sum(1 for _ in r)}
    except BaseException as e:                                   # a syntax or evaluation error is a result
        out = {"status": "error", "error": f"{type(e).__name__}: {e}"}
    out["seconds"] = round(time.time() - t, 2)
    conn.send(out)
    conn.close()


def run_query(store_dir, text, timeout):
    """One query in its own process. Returns a dict with status ok, error or timeout."""
    ctx = mp.get_context("spawn")
    parent, child = ctx.Pipe(duplex=False)
    p = ctx.Process(target=_run, args=(store_dir, text, child))
    p.start()
    child.close()
    try:
        out = parent.recv() if parent.poll(timeout) else {"status": "timeout", "seconds": timeout}
    except EOFError:
        out = {"status": "error", "error": "the query process ended without an answer"}
    if p.is_alive():
        p.kill()
    p.join(30)
    return out


def write_csv(path, out):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(out.get("variables", []))
        for row in out.get("rows", []):
            w.writerow(["" if c is None else c["v"] for c in row])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--graph", required=True, help="builder id, or 'human'")
    ap.add_argument("--work", help="folder with extension.ttl and tdb_data.ttl (default results/work_r2/<graph>/<graph>)")
    ap.add_argument("--queries", required=True, nargs="+", help="a folder of .rq files, or .rq files")
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="seconds per query")
    ap.add_argument("--store-root", default=os.path.join("/tmp", os.environ.get("USER", "user") + "_kg"))
    args = ap.parse_args()
    work = args.work or os.path.join(ROOT, "results", "work_r2", args.graph, args.graph)
    files = []
    for q in args.queries:
        files += sorted(glob.glob(os.path.join(q, "*.rq"))) if os.path.isdir(q) else [q]
    os.makedirs(args.out, exist_ok=True)
    store_dir, info = prepare_store(args.graph, work, args.store_root)
    print(f"== store {store_dir}: {info}", flush=True)
    summary = {"graph": args.graph, "work": os.path.relpath(work, ROOT), "store": info, "timeout_s": args.timeout,
               "pyoxigraph": __import__("pyoxigraph").__version__, "queries": {}}
    qdir = os.path.dirname(os.path.abspath(files[0])) if files else None
    if qdir:
        try:
            summary["queries_commit"] = subprocess.run(["git", "-C", qdir, "rev-parse", "HEAD"], capture_output=True,
                                                       text=True, timeout=30).stdout.strip() or None
        except Exception:
            summary["queries_commit"] = None
    for path in files:
        qid = os.path.splitext(os.path.basename(path))[0]
        with open(path, encoding="utf-8") as f:
            text = f.read()
        out = run_query(store_dir, text, args.timeout)
        out["query_file"] = path
        out["query_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
        with open(os.path.join(args.out, qid + ".json"), "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
        if out.get("kind") == "select":
            write_csv(os.path.join(args.out, qid + ".csv"), out)
        summary["queries"][qid] = {k: out.get(k) for k in ("status", "seconds", "error", "query_sha256")}
        summary["queries"][qid]["rows"] = len(out.get("rows", [])) if out.get("kind") == "select" else None
        print(f"== {qid}: {summary['queries'][qid]}", flush=True)
    with open(os.path.join(args.out, "run.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=1)


if __name__ == "__main__":
    main()
