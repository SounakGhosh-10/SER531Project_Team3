"""
Method A of prompts/sol_round2_vs_human.md: how close a build's ontology is to the human one.

    python slm/align.py                      # every Qwen build that loads; writes results/vs_human_r2/<builder>.json
    python slm/align.py qwen3.5-27b-r2-s1    # one build, printed in full

Terms compared: the classes, object properties and datatype properties that a build declares in its
own namespace in extension.ttl. For the human build these are 4 classes, 4 object properties and
7 datatype properties (15 terms); the Schema.org terms it also declares are its upper-level link,
not TDB terms, and are left out.

Counterparts use the same column correspondence as slm/port_query.py, read from the two mapping.json
files. Every term gets the role(s) it plays when the loader turns a TDB row into triples:
  class      "node for <key>": the class of a node kind (one per row, one per value of a column, the
             compound), or of the fixed individuals a map link chooses by a column
  property   "carries <column>": a literal of that column; or a link from a row's node to its node
             for that column (process, compound, study, scale, ...); or a map link on that column
             "link <key> to <key>": a link between two node kinds that is not of the form above
A human term has a counterpart in the build if a term of the same sort (class or property) that
the build's mapping uses shares a role with it, and the other way round. The counterpart may be a
term the build reuses from SAWGraph or another vocabulary for that job (for example
coso:ofDSSToxSubstance for the link from a row to its compound, where the human ontology has its
own ext:ofSubstance); the totals count only the terms each ontology declares in its own namespace.
A term the mapping never uses has no role and no counterpart.

  recall     human terms with a counterpart in the build / 15
  precision  build terms with a counterpart in the human build / build terms
  F1         harmonic mean

For the human terms that are matched, three agreements are reported (counts):
  kind       a counterpart has the same kind (class, object property, datatype property)
  datatype   for datatype properties matched to a datatype property: the same xsd datatype for the column
  structure  a counterpart is placed the same way: a literal on a node with the same key, a link from
             a row node to a node with the same key, a map link from a row node, a class of nodes made
             the same way (per row, per the same column, or fixed individuals)

Upper-level link: whether extension.ttl ties one of the build's terms (subclass, subproperty,
equivalence or SKOS match) to Schema.org, Wikidata or Data Commons; other outside vocabularies tied
in the same way are listed.

Graph content is not measured again: the recall and join numbers of results/metrics_r2/ are copied.
"""
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import make_answer_prompt as mp  # noqa: E402

OUT = os.path.join(ROOT, "results", "vs_human_r2")
PREDEFINED = {"rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#", "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
              "owl": "http://www.w3.org/2002/07/owl#", "xsd": "http://www.w3.org/2001/XMLSchema#",
              "skos": "http://www.w3.org/2004/02/skos/core#", "dcterms": "http://purl.org/dc/terms/"}
UPPER = {"Schema.org": ("http://schema.org/", "https://schema.org/"),
         "Wikidata": ("http://www.wikidata.org/", "https://www.wikidata.org/"),
         "Data Commons": ("http://datacommons.org/", "https://datacommons.org/", "https://www.datacommons.org/")}
NOT_OUTSIDE = ("http://www.w3.org/1999/02/22-rdf-syntax-ns#", "http://www.w3.org/2000/01/rdf-schema#",
               "http://www.w3.org/2002/07/owl#", "http://www.w3.org/2001/XMLSchema#",
               "http://w3id.org/coso/", "http://w3id.org/DSSTox/", "http://w3id.org/sawgraph")


def norm_key(one_per):
    if one_per == "row":
        return ("row",)
    if one_per == "substance":
        return ("form_of_contaminant",)
    return (one_per,) if isinstance(one_per, str) else tuple(one_per)


def raw_key(one_per):
    return one_per if isinstance(one_per, str) else "+".join(one_per)


class Onto:
    def __init__(self, graph):
        import rdflib
        from rdflib import OWL, RDF
        self.graph = graph
        work = mp.work_dir(graph)
        with open(os.path.join(work, "mapping.json"), encoding="utf-8") as f:
            self.mapping = json.load(f)
        self.ns = f"http://w3id.org/sawgraph-tdb/{graph}"
        self.prefixes = dict(PREDEFINED, **self.mapping.get("prefixes", {}))
        g = rdflib.Graph()
        g.parse(os.path.join(work, "extension.ttl"), format="turtle")
        self.g = g
        self.terms = {}                                              # IRI -> kind
        for t, kind in ((OWL.Class, "class"), (OWL.ObjectProperty, "object property"), (OWL.DatatypeProperty, "datatype property")):
            for s in g.subjects(RDF.type, t):
                if str(s).startswith(self.ns) and str(s) not in self.terms:
                    self.terms[str(s)] = kind
        self.types = defaultdict(set)
        for s, o in g.subject_objects(RDF.type):
            self.types[str(s)].add(str(o))
        self.use_kind = {}                                           # IRI -> kind, from how the mapping uses the term
        self.roles = defaultdict(set)                                # IRI -> roles
        self.places = defaultdict(set)                               # (IRI, role) -> placements
        self.dtypes = defaultdict(set)                               # (IRI, column) -> datatypes
        self._roles()

    def iri(self, curie):
        if curie.startswith("http://") or curie.startswith("https://"):
            return curie
        prefix, _, local = curie.partition(":")
        return self.prefixes.get(prefix, prefix + ":") + local

    def _add(self, term, role, place, kind):
        self.roles[term].add(role)
        self.places[(term, role)].add(place)
        self.use_kind.setdefault(term, kind)

    def kind(self, term):
        return self.terms.get(term) or self.use_kind.get(term)

    def name(self, term):
        if term.startswith(self.ns):
            return term[len(self.ns):].lstrip("#/")
        for prefix, base in sorted(self.prefixes.items(), key=lambda kv: -len(kv[1])):
            if term.startswith(base):
                return f"{prefix}:{term[len(base):]}"
        return term

    def _roles(self):
        kinds = {n["id"]: n for n in self.mapping["nodes"]}
        for n in self.mapping["nodes"]:
            key, raw = norm_key(n["one_per"]), raw_key(n["one_per"])
            row = n["one_per"] == "row"
            for cls in ([n["class"]] if isinstance(n["class"], str) else n["class"]):
                self._add(self.iri(cls), ("node", key), ("nodes per", raw), "class")
            for v in n.get("values", []):
                p = self.iri(v["property"])
                self._add(p, ("carries", v["column"]), ("literal on", key), "datatype property")
                self.dtypes[(p, v["column"])].add(v.get("datatype", "xsd:string"))
            for link in n.get("links", []):
                p = self.iri(link["property"])
                if "node" in link:
                    t = kinds.get(link["node"])
                    if t is None or link["node"] == n["id"]:
                        continue
                    tkey = norm_key(t["one_per"])
                    if row and t["one_per"] != "row":
                        for c in tkey:
                            self._add(p, ("carries", c), ("link from a row node to a node per", raw_key(t["one_per"])), "object property")
                    else:
                        self._add(p, ("link", key, tkey), ("link", raw, raw_key(t["one_per"])), "object property")
                elif "map" in link:
                    self._add(p, ("carries", link["column"]), ("map link from", key), "object property")
                    for ind in link["map"].values():
                        for cls in self.types.get(self.iri(ind), ()):
                            if cls.startswith(self.ns):
                                self._add(cls, ("node", (link["column"],)), ("fixed individuals chosen by", link["column"]), "class")

    def upper(self):
        from rdflib import OWL, RDFS, URIRef
        from rdflib.namespace import SKOS
        preds = {RDFS.subClassOf, RDFS.subPropertyOf, OWL.equivalentClass, OWL.equivalentProperty, OWL.sameAs, RDFS.seeAlso,
                 SKOS.exactMatch, SKOS.closeMatch, SKOS.broadMatch, SKOS.narrowMatch, SKOS.relatedMatch}
        found, other = defaultdict(list), defaultdict(int)
        for s, p, o in self.g:
            if p not in preds or not isinstance(o, URIRef) or not str(s).startswith(self.ns) or str(o).startswith(self.ns):
                continue
            hit = False
            for name, bases in UPPER.items():
                if str(o).startswith(bases):
                    found[name].append(f"{str(s)[len(self.ns):].lstrip('#/')} {self.g.namespace_manager.normalizeUri(p)} {o}")
                    hit = True
            if not hit and not str(o).startswith(NOT_OUTSIDE):
                base = str(o).rsplit("#", 1)[0] + "#" if "#" in str(o) else str(o).rsplit("/", 1)[0] + "/"
                other[base] += 1
        return {"links_to_schema_org_wikidata_or_data_commons": bool(found), "upper_level_links": dict(found),
                "other_outside_vocabularies_tied_to_terms": dict(other)}


def sort_of(kind):
    return "class" if kind == "class" else "property"


def align(human, build):
    def counterparts(a, b, term):
        return sorted(t for t in list(b.roles) if b.kind(t) and sort_of(b.kind(t)) == sort_of(a.terms[term]) and a.roles[term] & b.roles[t])

    h_match = {t: counterparts(human, build, t) for t in human.terms}
    b_match = {t: counterparts(build, human, t) for t in build.terms}
    n_h, n_b = len(human.terms), len(build.terms)
    hit_h, hit_b = sum(1 for v in h_match.values() if v), sum(1 for v in b_match.values() if v)
    recall, precision = hit_h / n_h, (hit_b / n_b if n_b else 0.0)
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0

    kind_ok = dt_ok = dt_n = struct_ok = 0
    detail = {}
    for t, cps in h_match.items():
        short = t[len(human.ns):].lstrip("#/")
        entry = {"kind": human.terms[t], "roles": sorted(" ".join(map(str, r)) for r in human.roles[t]),
                 "counterparts": [build.name(c) for c in cps]}
        if cps:
            same_kind = any(build.kind(c) == human.terms[t] for c in cps)
            kind_ok += same_kind
            entry["same_kind"] = same_kind
            same_struct = any(human.places[(t, r)] & build.places[(c, r)] for c in cps for r in human.roles[t] & build.roles[c])
            struct_ok += same_struct
            entry["same_structure"] = same_struct
            if human.terms[t] == "datatype property":
                pairs = [(c, r[1]) for c in cps if build.kind(c) == "datatype property"
                         for r in human.roles[t] & build.roles[c] if r[0] == "carries"]
                if pairs:
                    dt_n += 1
                    same_dt = any(human.dtypes[(t, col)] & build.dtypes[(c, col)] for c, col in pairs)
                    dt_ok += same_dt
                    entry["same_datatype"] = same_dt
                    entry["datatypes"] = {"human": sorted(set().union(*[human.dtypes[(t, col)] for _, col in pairs])),
                                          "build": sorted(set().union(*[build.dtypes[(c, col)] for c, col in pairs]))}
        detail[short] = entry
    return {
        "human_terms": n_h, "build_terms": n_b,
        "human_terms_with_counterpart": hit_h, "build_terms_with_counterpart": hit_b,
        "recall": round(recall, 4), "precision": round(precision, 4), "f1": round(f1, 4),
        "matched_human_terms": hit_h,
        "same_kind": kind_ok, "same_structure": struct_ok,
        "datatype_pairs": dt_n, "same_datatype": dt_ok,
        "build_terms_without_counterpart": sorted(t[len(build.ns):].lstrip("#/") for t, v in b_match.items() if not v),
        "build_terms_not_used_by_the_mapping": sorted(t[len(build.ns):].lstrip("#/") for t in build.terms if not build.roles[t]),
        "human_terms_matched_by_a_reused_term_only": sorted(human.name(t) for t, v in h_match.items() if v and not any(c in build.terms for c in v)),
        "human_terms_detail": detail,
        "upper_level": build.upper(),
    }


def graph_content(graph):
    with open(os.path.join(ROOT, "results", "metrics_r2", graph + ".json"), encoding="utf-8") as f:
        m = json.load(f)
    rec = (m.get("B_accurate") or {}).get("recall") or {}
    join = (m.get("C_traversable") or {}).get("join") or {}
    return {"recall_overall": (rec.get("spec") or {}).get("overall"), "recall_overall_outgoing_edges_only": (rec.get("strict") or {}).get("overall"),
            "join": join.get("share"), "source": f"results/metrics_r2/{graph}.json"}


def main():
    args = sys.argv[1:]
    human = Onto("human")
    graphs = args or [g for g in mp.loading_graphs() if g != "human"]
    os.makedirs(OUT, exist_ok=True)
    print("human terms:", len(human.terms), "| human upper-level:", human.upper()["links_to_schema_org_wikidata_or_data_commons"],
          "| human graph content:", graph_content("human"))
    print("builder".ljust(22), "terms  matchH  matchB  recall  prec    F1     kind  struct  dtype  upper")
    for g in graphs:
        build = Onto(g)
        a = align(human, build)
        a["graph_content"] = graph_content(g)
        path = os.path.join(OUT, g + ".json")
        doc = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {"builder": g}
        doc["A_alignment"] = a
        with open(path, "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=1)
        print(g.ljust(22), f"{a['build_terms']:>5}  {a['human_terms_with_counterpart']:>2}/{a['human_terms']}   {a['build_terms_with_counterpart']:>2}/{a['build_terms']:<3}"
              f"  {a['recall']:.3f}   {a['precision']:.3f}   {a['f1']:.3f}  {a['same_kind']:>2}/{a['matched_human_terms']:<2} {a['same_structure']:>2}/{a['matched_human_terms']:<2}"
              f"  {a['same_datatype']}/{a['datatype_pairs']}    {'yes' if a['upper_level']['links_to_schema_org_wikidata_or_data_commons'] else 'no'}"
              f"  {list(a['upper_level']['other_outside_vocabularies_tied_to_terms']) or ''}")
        if args:
            print(json.dumps(a, indent=1))
    # the human build against itself, as a check of the method
    self_a = align(human, human)
    print("human against itself:", {k: self_a[k] for k in ("recall", "precision", "f1", "same_kind", "same_structure", "same_datatype", "datatype_pairs")})


if __name__ == "__main__":
    main()
