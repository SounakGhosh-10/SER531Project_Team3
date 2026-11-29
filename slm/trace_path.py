"""
Show the paths behind B3's hop counts for one build that was evaluated in round 2.

    python slm/trace_path.py qwen3.5-9b-r2-s3                   # all edges
    python slm/trace_path.py qwen3.5-9b-r2-s3 --instance-only   # no rdf:type edges, no ontology triples

The B3 search (slm/evaluate.py) starts at the paper manufacturing facilities and measures the distance
to the nodes made from the TDB rows of each substance detected downstream. For each distinct hop
count among those substances, this prints one shortest path with the predicate of every step, so a
reader can see which way the search went. It reads results/work_r2/<builder>/<builder>/ and writes
nothing.
"""
import argparse
import gzip
import json
import os
import sys
from collections import defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import evaluate as ev  # noqa: E402
import validate  # noqa: E402


def main():
    import pyoxigraph as ox
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("builder")
    ap.add_argument("--instance-only", action="store_true")
    ap.add_argument("--max-hops", type=int, default=ev.B3_MAX_HOPS)
    args = ap.parse_args()
    work = os.path.join(ev.RESULTS, "work_r2", args.builder, args.builder)

    store = ox.Store()
    with gzip.open(ev.BASE_NT_R2, "rb") as f:
        store.bulk_load(input=f, format=ox.RdfFormat.N_TRIPLES, to_graph=ox.NamedNode(ev.G_BASE))
    for path in validate.ONTOLOGIES:
        store.bulk_load(path=path, format=ox.RdfFormat.TURTLE, to_graph=ox.NamedNode(ev.G_COSO))
    store.bulk_load(path=os.path.join(work, "extension.ttl"), format=ox.RdfFormat.TURTLE, to_graph=ox.NamedNode(ev.G_EXT))
    store.bulk_load(path=os.path.join(work, "tdb_data.ttl"), format=ox.RdfFormat.TURTLE, to_graph=ox.NamedNode(ev.G_TDB))
    rows, crosswalk = ev.read_csv(ev.TDB_CSV), ev.read_csv(ev.CROSSWALK)
    with open(os.path.join(work, "row_nodes.json"), encoding="utf-8") as f:
        row_nodes = json.load(f)
    exp2 = ev.base_expected_r2(store, rows, crosswalk)
    cg = ev.Combined(store)
    names = [None] * cg.n
    for key, i in cg.ids.items():
        names[i] = key

    iri_forms = defaultdict(set)
    for r in crosswalk:
        for i in r["sawgraph_substances"].split():
            iri_forms[i].add(r["tdb_form"])
    form_rows = defaultdict(list)
    for r in rows:
        form_rows[r["form_of_contaminant"]].append(r["row_id"])

    def row_targets(sub):
        t = set()
        for form in iri_forms.get(sub, ()):
            for rid in form_rows[form]:
                for n in row_nodes.get(rid, []):
                    t.add(cg.iri(n))
        return t - {None, cg.iri(sub)}

    # BFS from the paper facilities, keeping one parent per node
    indptr, indices = cg.csr(args.instance_only)
    dist = np.full(cg.n, -1, dtype=np.int16)
    parent = np.full(cg.n, -1, dtype=np.int64)
    frontier = np.unique(np.asarray(sorted({cg.iri(f) for f in exp2["B3"]["paper_facilities"]} - {None}), dtype=np.int64))
    dist[frontier] = 0
    n_start = len(frontier)
    for depth in range(1, args.max_hops + 1):
        st, en = indptr[frontier], indptr[frontier + 1]
        counts = en - st
        total = int(counts.sum())
        if total == 0:
            break
        idx = np.repeat(st - np.concatenate(([0], np.cumsum(counts)[:-1])), counts) + np.arange(total)
        nb, src = indices[idx], np.repeat(frontier, counts)
        new = dist[nb] < 0
        nb, src = nb[new], src[new]
        if len(nb) == 0:
            break
        uniq, first = np.unique(nb, return_index=True)
        dist[uniq] = depth
        parent[uniq] = src[first]
        frontier = uniq

    def term(key):
        if key.startswith("<"):
            return ox.NamedNode(key[1:-1])
        if key.startswith("_:"):
            return ox.BlankNode(key[2:])
        return None                                   # a literal is never a subject

    def step(a, b):
        """Predicates of the triples that connect two nodes, with their direction and graph."""
        out = []
        for s, o, arrow in ((a, b, "-->"), (b, a, "<--")):
            subj = term(names[s])
            if subj is None:
                continue
            for q in store.quads_for_pattern(subj, None, None, None):
                if str(q.object) == names[o]:
                    out.append(f"{arrow} {q.predicate.value}  [{q.graph_name.value.rsplit(':', 1)[1]}]")
        return sorted(set(out))

    def label(i):
        return names[i] if len(names[i]) < 160 else names[i][:157] + "..."

    print(f"builder {args.builder}, {'without rdf:type edges and ontology triples' if args.instance_only else 'all edges'}, "
          f"start nodes: {n_start} paper facilities")
    shown = {}
    for sub in exp2["B3"]["substances_with_tdb_rows"]:
        t = sorted(row_targets(sub))
        reach = [(int(dist[i]), i) for i in t if dist[i] >= 0]
        d = min(reach)[0] if reach else None
        shown.setdefault(d, []).append((sub, min(reach)[1] if reach else None))
    for d in sorted(shown, key=lambda x: (x is None, x)):
        subs = shown[d]
        print(f"\n== {len(subs)} substance(s) at {d} hops: " + ", ".join(ev.short(s) for s, _ in subs))
        if d is None:
            continue
        sub, node = subs[0]
        path = [node]
        while parent[path[-1]] >= 0:
            path.append(int(parent[path[-1]]))
        path.reverse()
        print(f"   one shortest path for {ev.short(sub)} ({exp2['names'].get(ev.short(sub))}):")
        for a, b in zip(path, path[1:]):
            print(f"   {label(a)}")
            for line in step(a, b) or ["(no connecting triple found)"]:
                print(f"       {line}")
        print(f"   {label(path[-1])}")


if __name__ == "__main__":
    main()
