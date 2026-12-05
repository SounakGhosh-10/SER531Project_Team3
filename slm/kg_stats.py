"""
Statistics of the human combined graph (Step 7 of prompts/sol_round2_vs_human.md).

    python slm/kg_stats.py            # inside an sbatch job; writes results/KG_STATS_r2.md and results/kg_stats_r2.json

The graph is loaded the way slm/evaluate.py loads it (slm/run_queries.py): the round 2 base graph,
the three ContaminOSO files, the human build's extension.ttl and its tdb_data.ttl, as four named
graphs. Every number below is a count from a SPARQL query on that store, or from extension.ttl.
"""
import itertools
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import run_queries as rq  # noqa: E402

G = {"base": "urn:g:base", "contaminoso": "urn:g:contaminoso", "extension": "urn:g:extension", "tdb_data": "urn:g:tdb"}
EXT = "http://w3id.org/sawgraph-tdb/human#"
COSO = "http://w3id.org/coso/v1/contaminoso#"
PRE = (f"PREFIX ext: <{EXT}> PREFIX coso: <{COSO}> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> "
       "PREFIX owl: <http://www.w3.org/2002/07/owl#> PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> ")


def main():
    import pyoxigraph as ox
    work = os.path.join(ROOT, "results", "work_r2", "human", "human")
    store_dir, info = rq.prepare_store("human", work, os.environ.get("KG_STORE_ROOT") or os.path.join("/tmp", os.environ.get("USER", "user") + "_kg"))
    store = ox.Store.read_only(store_dir)

    def rows(q):
        return [[None if c is None else c.value for c in sol] for sol in store.query(PRE + q, use_default_graph_as_union=True)]

    def one(q):
        t = time.time()
        n = int(rows(q)[0][0])
        print(f"   {n:>12,}  {time.time() - t:6.1f}s  {' '.join(q.split())[:110]}", flush=True)
        return n

    out = {"store": info, "pyoxigraph": ox.__version__}
    # triples that occur in two parts (a count of distinct triples over 10.5 million rows did not finish in 20 minutes)
    order = sorted(G, key=lambda k: info["per_graph"][k])
    out["shared_between_parts"] = {
        f"{a} and {b}": one(f"SELECT (COUNT(*) AS ?n) WHERE {{ GRAPH <{G[a]}> {{ ?s ?p ?o }} FILTER EXISTS {{ GRAPH <{G[b]}> {{ ?s ?p ?o }} }} }}")
        for a, b in itertools.combinations(order, 2)}
    # the extension as declared
    decl = {}
    for name, cls in (("classes", "owl:Class"), ("object properties", "owl:ObjectProperty"),
                      ("datatype properties", "owl:DatatypeProperty"), ("individuals", "owl:NamedIndividual")):
        r = rows(f"SELECT ?s WHERE {{ GRAPH <{G['extension']}> {{ ?s a {cls} }} }} ORDER BY ?s")
        own = [x[0] for x in r if x[0].startswith(EXT)]
        decl[name] = {"declared": len(r), "in the build's namespace": len(own), "others": [x[0] for x in r if not x[0].startswith(EXT)],
                      "own": [x[len(EXT):] for x in own]}
    out["extension"] = decl
    # instances per class
    out["tdb_instances_per_class"] = [[c, int(n)] for c, n in rows(
        f"SELECT ?c (COUNT(DISTINCT ?s) AS ?n) WHERE {{ GRAPH <{G['tdb_data']}> {{ ?s a ?c }} }} GROUP BY ?c ORDER BY DESC(?n)")]
    out["scale_individuals_use"] = [[c, int(n)] for c, n in rows(
        f"SELECT ?i (COUNT(DISTINCT ?s) AS ?n) WHERE {{ GRAPH <{G['tdb_data']}> {{ ?s ext:hasScale ?i }} }} GROUP BY ?i ORDER BY DESC(?n)")]
    out["sawgraph_instances_per_class"] = [[c, int(n)] for c, n in rows(
        f"SELECT ?c (COUNT(DISTINCT ?s) AS ?n) WHERE {{ GRAPH <{G['base']}> {{ ?s a ?c }} }} GROUP BY ?c ORDER BY DESC(?n)")]
    out["tdb_triples_per_property"] = [[p, int(n)] for p, n in rows(
        f"SELECT ?p (COUNT(*) AS ?n) WHERE {{ GRAPH <{G['tdb_data']}> {{ ?s ?p ?o }} }} GROUP BY ?p ORDER BY DESC(?n)")]
    # the join between the two sources
    sub = f"{{ SELECT DISTINCT ?s WHERE {{ GRAPH <{G['tdb_data']}> {{ ?r ext:ofSubstance ?s }} }} }}"
    out["join"] = {
        "tdb_rows": one(f"SELECT (COUNT(DISTINCT ?r) AS ?n) WHERE {{ GRAPH <{G['tdb_data']}> {{ ?r a ext:RemovalResult }} }}"),
        "tdb_rows_linked_to_a_substance": one(f"SELECT (COUNT(DISTINCT ?r) AS ?n) WHERE {{ GRAPH <{G['tdb_data']}> {{ ?r ext:ofSubstance ?s }} }}"),
        "tdb_substance_nodes": one(f"SELECT (COUNT(*) AS ?n) WHERE {{ {sub} }}"),
        "tdb_substance_nodes_that_are_sawgraph_substances": one(
            f"SELECT (COUNT(*) AS ?n) WHERE {{ {sub} FILTER(STRSTARTS(STR(?s), 'http://w3id.org/DSSTox/v1/')) }}"),
        "of_those_with_an_observation_in_sawgraph": one(
            f"SELECT (COUNT(*) AS ?n) WHERE {{ {sub} FILTER EXISTS {{ GRAPH <{G['base']}> {{ ?o coso:ofDSSToxSubstance ?s }} }} }}"),
        "of_those_with_a_detected_result_in_sawgraph": one(
            # the detected substances are collected once and joined (an EXISTS per substance did not finish in 14 minutes)
            f"SELECT (COUNT(*) AS ?n) WHERE {{ {sub} {{ SELECT DISTINCT ?s WHERE {{ GRAPH <{G['base']}> {{ ?o coso:ofDSSToxSubstance ?s ; "
            "coso:hasResult ?res . ?res coso:measurementValue ?v . FILTER(isNumeric(?v)) } } } }"),
        "sawgraph_substances_with_an_observation": one(
            f"SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE {{ GRAPH <{G['base']}> {{ ?o coso:ofDSSToxSubstance ?s }} }}"),
        "tdb_rows_whose_substance_has_an_observation": one(
            f"SELECT (COUNT(DISTINCT ?r) AS ?n) WHERE {{ GRAPH <{G['tdb_data']}> {{ ?r ext:ofSubstance ?s }} "
            f"FILTER EXISTS {{ GRAPH <{G['base']}> {{ ?o coso:ofDSSToxSubstance ?s }} }} }}"),
    }
    comp = rows(f"SELECT ?s ?l WHERE {{ GRAPH <{G['tdb_data']}> {{ ?r ext:ofSubstance ?s . ?s rdfs:label ?l }} }} GROUP BY ?s ?l")
    names = {}
    for s, l in comp:
        names.setdefault(l, []).append(s)
    observed = {x[0] for x in rows(f"SELECT DISTINCT ?s WHERE {{ {sub} FILTER EXISTS {{ GRAPH <{G['base']}> {{ ?o coso:ofDSSToxSubstance ?s }} }} }}")}
    out["join"]["tdb_compounds"] = len(names)
    out["join"]["tdb_compounds_with_a_sawgraph_substance"] = sum(1 for v in names.values() if any(s.startswith("http://w3id.org/DSSTox/") for s in v))
    out["join"]["tdb_compounds_whose_sawgraph_substance_has_an_observation"] = sum(1 for v in names.values() if any(s in observed for s in v))

    with open(os.path.join(ROOT, "results", "kg_stats_r2.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)

    def short(iri):
        for base, p in ((EXT, "ext:"), (COSO, "coso:"), ("http://w3id.org/sawgraph/v1/me-egad#", "me_egad:"), ("http://w3id.org/fio/v1/epa-frs#", "frs:"),
                        ("http://w3id.org/fio/v1/fio#", "fio:"), ("https://www.opengis.net/def/schema/hy_features/hyf/", "hyf:"),
                        ("http://stko-kwg.geog.ucsb.edu/lod/ontology/", "kwg-ont:"), ("http://www.w3.org/2002/07/owl#", "owl:"),
                        ("http://www.w3.org/2000/01/rdf-schema#", "rdfs:"), ("http://www.w3.org/1999/02/22-rdf-syntax-ns#", "rdf:"),
                        ("http://purl.org/dc/terms/", "dcterms:"), ("https://schema.org/", "schema:"), ("http://www.w3.org/ns/sosa/", "sosa:"),
                        ("http://www.opengis.net/ont/geosparql#", "geo:"), ("http://www.w3.org/2004/02/skos/core#", "skos:")):
            if iri.startswith(base):
                return p + iri[len(base):]
        return iri

    def tab(head, body):
        return "\n".join(["| " + " | ".join(head) + " |", "|" + "|".join("---" if i == 0 else "---:" for i in range(len(head))) + "|"]
                         + ["| " + " | ".join(str(c) for c in r) + " |" for r in body])

    pg, j, d = info["per_graph"], out["join"], out["extension"]
    md = f"""# Statistics of the human combined graph (round 2)

The graph that the ground-truth queries run on: SAWGraph's Maine data (`base/maine_base_r2.nt.gz`), the three ContaminOSO ontology files, the human build's `extension.ttl` and the TDB rows loaded with its `mapping.json` (`tdb_data.ttl`). Human build: branch `human-build-v2`, commit `39a55ce`. Every number is a count from a SPARQL query on the pyoxigraph store (`slm/kg_stats.py`, numbers in `results/kg_stats_r2.json`).

## Triples

{tab(["Part", "Triples"], [["SAWGraph Maine data (base graph, round 2)", f"{pg['base']:,}"], ["ContaminOSO ontology files", f"{pg['contaminoso']:,}"],
                            ["Human extension ontology (`extension.ttl`)", f"{pg['extension']:,}"], ["TDB rows as loaded (`tdb_data.ttl`)", f"{pg['tdb_data']:,}"],
                            ["**Total**", f"**{info['quads']:,}**"]])}

Triples that occur in two parts: {", ".join(f"{k} {v:,}" for k, v in out["shared_between_parts"].items())}.

## The extension ontology

{tab(["Kind", "Declared in `extension.ttl`", "In the build's namespace", "Names (own namespace)"],
     [[k, v["declared"], v["in the build's namespace"], ", ".join(f"`{x}`" for x in v["own"])] for k, v in d.items()])}

Declared outside the namespace (the upper-level link to Schema.org): {", ".join(f"`{short(x)}`" for v in d.values() for x in v["others"]) or "none"}.

## Instances per class, TDB part

{tab(["Class", "Instances"], [[f"`{short(c)}`", f"{n:,}"] for c, n in out["tdb_instances_per_class"]])}

`ext:Scale` has four fixed individuals, declared in the ontology. Rows that use each: {", ".join(f"`{short(i)}` {n:,}" for i, n in out["scale_individuals_use"])}.

## Triples per property, TDB part

{tab(["Property", "Triples"], [[f"`{short(p)}`", f"{n:,}"] for p, n in out["tdb_triples_per_property"]])}

## Instances per class, SAWGraph part

{tab(["Class", "Instances"], [[f"`{short(c)}`", f"{n:,}"] for c, n in out["sawgraph_instances_per_class"]])}

## The join between the two sources

A TDB row is linked by `ext:ofSubstance` to the node of its compound. When `build_pack/substance_crosswalk.csv` lists SAWGraph substances for the compound, that node is the SAWGraph substance itself (both of them when SAWGraph keeps the acid and its anion apart); otherwise the loader makes a new node.

{tab(["Count", "Number"], [
    ["TDB rows", f"{j['tdb_rows']:,}"],
    ["TDB rows linked to a substance node", f"{j['tdb_rows_linked_to_a_substance']:,}"],
    ["TDB compounds (distinct names)", j["tdb_compounds"]],
    ["TDB compounds whose node is a SAWGraph substance", j["tdb_compounds_with_a_sawgraph_substance"]],
    ["TDB compounds whose SAWGraph substance has at least one observation in the Maine data", j["tdb_compounds_whose_sawgraph_substance_has_an_observation"]],
    ["Substance nodes the TDB rows link to", j["tdb_substance_nodes"]],
    ["... that are SAWGraph (DSSTox) substances", j["tdb_substance_nodes_that_are_sawgraph_substances"]],
    ["... that have at least one observation in the Maine data", j["of_those_with_an_observation_in_sawgraph"]],
    ["... that have at least one detected (numeric) result in the Maine data", j["of_those_with_a_detected_result_in_sawgraph"]],
    ["SAWGraph substances with at least one observation in the Maine data", j["sawgraph_substances_with_an_observation"]],
    ["TDB rows whose substance has at least one observation in the Maine data", f"{j['tdb_rows_whose_substance_has_an_observation']:,}"]])}
"""
    with open(os.path.join(ROOT, "results", "KG_STATS_r2.md"), "w", encoding="utf-8") as f:
        f.write(md)
    print(md[:1500])


if __name__ == "__main__":
    main()
