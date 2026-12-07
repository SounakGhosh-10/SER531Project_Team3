"""
Graph browser for the comparison of the human build with the Qwen builds.

    python app/build_store.py        # once, writes app/store/
    python app/server.py             # then open http://127.0.0.1:8531

The page has three steps: choose a graph, look at how it is built (its ontology and its data, as a
node-link graph that can be expanded), and run SPARQL on it. A query on a graph sees the union of
the SAWGraph Maine data, ContaminOSO, that build's ontology and the TDB rows as loaded with that
build's mapping. This is the combined graph the evaluation used.

Only the Python standard library and pyoxigraph are needed. The store is opened read-only. A query
typed by the user runs in a separate process, so it can be stopped at its time limit.
"""
import argparse
import csv
import json
import mimetypes
import multiprocessing as mp
import os
import re
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pyoxigraph as ox

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
STATIC = os.path.join(HERE, "static")
RESULTS = os.path.join(ROOT, "results")

RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
OWL = "http://www.w3.org/2002/07/owl#"
XSD = "http://www.w3.org/2001/XMLSchema#"
SKOS = "http://www.w3.org/2004/02/skos/core#"
COSO = "http://w3id.org/coso/v1/contaminoso#"
EXT_NS = "http://w3id.org/sawgraph-tdb/%s#"
DATA_NS = "http://w3id.org/sawgraph-tdb/%s/data#"
RDF_TYPE = ox.NamedNode(RDF + "type")
RDFS_LABEL = ox.NamedNode(RDFS + "label")
SKOS_ALT = ox.NamedNode(SKOS + "altLabel")
SUBSTANCE = COSO + "Substance"

PREFIXES = [
    ("coso", COSO), ("dsstox", "http://w3id.org/DSSTox/v1/"), ("pfas", "http://w3id.org/pfas/v1/"),
    ("me_egad", "http://w3id.org/sawgraph/v1/me-egad#"), ("me_egad_data", "http://w3id.org/sawgraph/v2/me-egad-data#"),
    ("us_wqp", "http://w3id.org/sawgraph/v1/us-wqp#"), ("fio", "http://w3id.org/fio/v1/fio#"),
    ("naics", "http://w3id.org/fio/v1/naics#"), ("frs", "http://w3id.org/fio/v1/epa-frs#"),
    ("frs_data", "http://w3id.org/fio/v1/epa-frs-data#"), ("kwg-ont", "http://stko-kwg.geog.ucsb.edu/lod/ontology/"),
    ("kwgr", "http://stko-kwg.geog.ucsb.edu/lod/resource/"), ("hyf", "https://www.opengis.net/def/schema/hy_features/hyf/"),
    ("hyfo", "http://hyfo.spatialai.org/v1/hyfo#"), ("comid", "https://geoconnex.us/nhdplusv2/comid/"),
    ("geo", "http://www.opengis.net/ont/geosparql#"), ("sosa", "http://www.w3.org/ns/sosa/"),
    ("unit", "http://qudt.org/vocab/unit/"), ("schema", "https://schema.org/"), ("dcterms", "http://purl.org/dc/terms/"),
    ("skos", SKOS), ("owl", OWL), ("rdfs", RDFS), ("rdf", RDF), ("xsd", XSD),
    ("geoId", "https://datacommons.org/browser/geoId/"),
]
GENERIC = {OWL + "Thing", OWL + "NamedIndividual", RDFS + "Resource", OWL + "Class", RDFS + "Class",
           "http://www.opengis.net/ont/geosparql#SpatialObject", "http://www.opengis.net/ont/geosparql#Feature",
           "http://www.w3.org/ns/sosa/FeatureOfInterest"}
SCHEMA_KINDS = {OWL + "Class": "Class", RDFS + "Class": "Class", OWL + "ObjectProperty": "Property",
                OWL + "DatatypeProperty": "Property", OWL + "AnnotationProperty": "Property",
                RDF + "Property": "Property", OWL + "Ontology": "Ontology"}

# The part of SAWGraph the questions use, as classes and the links between them. The numbers shown
# with it are counted from the base graph when the server first starts.
SAW_OBS, SAW_SAMPLE, SAW_POINT = COSO + "ContaminantObservation", COSO + "MaterialSample", COSO + "SamplePoint"
SAW_FAC, SAW_IND = "http://w3id.org/fio/v1/epa-frs#FRS-Facility", "http://w3id.org/fio/v1/fio#Industry"
SAW_FLOW = "https://www.opengis.net/def/schema/hy_features/hyf/HY_FlowPath"
P_RESULT, P_REGION = "pseudo:result", "pseudo:region"
SAW_CLASSES = [
    (SAW_OBS, "Contaminant Observation"), (SAW_SAMPLE, "Material Sample"), (SAW_POINT, "Sample Point"),
    (SAW_FAC, "FRS Facility"), (SAW_IND, "Industry (NAICS)"), (SAW_FLOW, "Flow Path"),
    (P_RESULT, "Measurement result"), (P_REGION, "S2 cell or town"),
]
SAW_LINKS = [
    (SAW_OBS, COSO + "ofDSSToxSubstance", SUBSTANCE), (SAW_OBS, COSO + "observedAtSamplePoint", SAW_POINT),
    (SAW_OBS, COSO + "analyzedSample", SAW_SAMPLE), (SAW_OBS, COSO + "hasResult", P_RESULT),
    (SAW_SAMPLE, COSO + "fromSamplePoint", SAW_POINT),
    (SAW_POINT, "http://stko-kwg.geog.ucsb.edu/lod/ontology/sfWithin", P_REGION),
    (SAW_FAC, "http://stko-kwg.geog.ucsb.edu/lod/ontology/sfWithin", P_REGION),
    (SAW_FAC, "http://w3id.org/fio/v1/fio#ofIndustry", SAW_IND),
    (SAW_FLOW, "http://stko-kwg.geog.ucsb.edu/lod/ontology/sfCrosses", P_REGION),
    (SAW_FLOW, "https://www.opengis.net/def/schema/hy_features/hyf/downstreamFlowPath", SAW_FLOW),
]
SAW_PRIORITY = [SUBSTANCE, SAW_OBS, SAW_SAMPLE, SAW_POINT, SAW_FAC, SAW_IND, SAW_FLOW]
PATTERNS = [
    (re.compile(r"me-egad-data#d\.egad\.result\.|us-wqp-data#d\.wqp\.result\.|\.result\."), "Measurement result"),
    (re.compile(r"lod/resource/s2\."), "S2 cell"),
    (re.compile(r"datacommons\.org/browser/geoId/|administrativeRegion"), "Administrative region"),
    (re.compile(r"qudt\.org/vocab/unit/"), "Unit"),
    (re.compile(r"me-egad#featureType\."), "Feature type"),
    (re.compile(r"sampleMaterialType"), "Sample material type"),
]

QUESTIONS = [
    ("S1", "SAWGraph", "Which private drinking-water wells in Cumberland County had a PFOS result above the federal limit?"),
    ("S2", "SAWGraph", "How many distinct PFAS were detected in groundwater samples in Kennebec County?"),
    ("S3", "SAWGraph", "Which facilities that EPA flags as PFAS-related are in Kennebec County, and what industry is each in?"),
    ("T1", "TDB", "Which treatment processes have reported removal results for PFOS?"),
    ("T2", "TDB", "What is the highest percent removal reported for PFOA by ion exchange at full scale, and which study reported it?"),
    ("T3", "TDB", "Which PFAS have full-scale granular activated carbon studies on groundwater?"),
    ("T4", "TDB", "Which treatment processes have only bench-scale evidence for GenX?"),
    ("B1", "Both", "For private drinking-water wells in Cumberland County with a PFOS result above the federal limit, which treatment processes have a full-scale study reporting at least 90% PFOS removal?"),
    ("B2", "Both", "Which PFAS detected in Maine groundwater samples have no treatability study in the TDB?"),
    ("B3", "Both", "Which PFAS detected in surface water downstream of a paper manufacturing facility have no full-scale treatability study in the TDB?"),
    ("B4", "Both", "For the five PFAS detected most often in Maine private drinking-water wells, what is the median percent removal reported for full-scale granular activated carbon?"),
    ("B5", "Both", "For the private drinking-water well with the most distinct PFAS detected, which treatment processes have a full-scale study reporting at least 90% removal for each of those PFAS?"),
]
PROPOSED = {"S3", "B3", "B5"}          # the gold answer of these comes from results/gold_r2/proposed/
SCORED_B = ["T1", "T2", "T3", "T4", "B1", "B2", "B3", "B4"]
MAX_ROWS = 2000

store = None
INFO = {}
_cache = {}
_cache_lock = threading.Lock()


# ----------------------------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------------------------
def graph_names(gid):
    return ["urn:g:tdb:" + gid, "urn:g:extension:" + gid, "urn:g:contaminoso", "urn:g:base"]


def graph_nodes(gid):
    return [ox.NamedNode(g) for g in graph_names(gid)]


def source_of(graph_name):
    if graph_name.startswith("urn:g:tdb:"):
        return "tdb"
    if graph_name.startswith("urn:g:extension:"):
        return "ontology"
    return "contaminoso" if graph_name == "urn:g:contaminoso" else "sawgraph"


def local(iri):
    cut = max(iri.rfind("#"), iri.rfind("/"))
    return iri[cut + 1:] or iri


def short(iri, gid=None):
    if gid:
        for name, ns in (("ext", EXT_NS % gid), ("data", DATA_NS % gid)):
            if iri.startswith(ns):
                return name + ":" + iri[len(ns):]
    for name, ns in PREFIXES:
        if iri.startswith(ns):
            return name + ":" + iri[len(ns):]
    return iri


def words(name):
    """removalValue -> removal value (for a term that has no label)."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name).replace("_", " ")


def select(query, gid=None):
    kw = {"default_graph": graph_nodes(gid), "named_graphs": graph_nodes(gid)} if gid else {}
    return [[(v.value if v is not None else None) for v in row] for row in store.query(query, **kw)]


def cached(key, make):
    with _cache_lock:
        if key in _cache:
            return _cache[key]
    value = make()
    with _cache_lock:
        if len(_cache) > 60000:
            for k in [k for k in _cache if k[0] == "node"]:
                del _cache[k]
        _cache[key] = value
    return value


def on_disk(name, make):
    """A value that takes seconds to compute and never changes for one store: kept in <store>/cache/."""
    def load():
        path = os.path.join(INFO["store_path"], "cache", name + ".json")
        if os.path.exists(path):
            return read_json(path)
        value = make()
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(value, f)
        except OSError:
            pass
        return value
    return cached(("disk", name), load)


def read_json(*parts):
    path = os.path.join(*parts)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_text(*parts):
    path = os.path.join(*parts)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return f.read()


def read_csv(*parts):
    path = os.path.join(*parts)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    if not rows:
        return {"variables": [], "rows": []}
    return {"variables": rows[0], "rows": rows[1:]}


# ----------------------------------------------------------------------------------------------
# one node: label, class, where it comes from
# ----------------------------------------------------------------------------------------------
def first_literal(node, predicate, gid):
    for g in graph_nodes(gid):
        for quad in store.quads_for_pattern(node, predicate, None, g):
            if isinstance(quad.object, ox.Literal):
                return quad.object.value
    return None


def types_of(node, gid):
    out = []
    for g in graph_nodes(gid):
        for quad in store.quads_for_pattern(node, RDF_TYPE, None, g):
            if isinstance(quad.object, ox.NamedNode) and quad.object.value not in out:
                out.append(quad.object.value)
    return out


def primary_class(iri, types, gid):
    """The one class a node is drawn with: the build's own class first, then the SAWGraph classes."""
    ns = EXT_NS % gid
    own = sorted(t for t in types if t.startswith(ns))
    if own:
        return own[0]
    for c in SAW_PRIORITY:
        if c in types:
            return c
    for t in types:
        if t in SCHEMA_KINDS:
            return SCHEMA_KINDS[t]
    rest = sorted(t for t in types if t not in GENERIC)
    if rest:
        return rest[0]
    for pattern, name in PATTERNS:
        if pattern.search(iri):
            return name
    return "Resource"


def describe(iri, gid):
    def make():
        node = ox.NamedNode(iri)
        types = types_of(node, gid)
        cls = primary_class(iri, types, gid)
        label = first_literal(node, RDFS_LABEL, gid) or first_literal(node, SKOS_ALT, gid)
        if cls in ("Class", "Property", "Ontology"):
            group = "schema"
        elif cls == SUBSTANCE:
            group = "bridge"
        elif iri.startswith("http://w3id.org/sawgraph-tdb/%s" % gid) or cls.startswith(EXT_NS % gid):
            group = "build"
        else:
            group = "sawgraph"
        return {"id": iri, "label": label or local(iri), "named": bool(label), "short": short(iri, gid), "cls": cls,
                "clsLabel": class_label(cls, gid), "group": group}
    return cached(("node", gid, iri), make)


def class_label(cls, gid):
    if not cls.startswith("http"):
        return cls
    def make():
        return first_literal(ox.NamedNode(cls), RDFS_LABEL, gid) or words(local(cls))
    return cached(("clslabel", gid, cls), make)


def term_label(iri, gid):
    def make():
        return first_literal(ox.NamedNode(iri), RDFS_LABEL, gid) or words(local(iri))
    return cached(("term", gid, iri), make)


def node_details(iri, gid, per=12):
    node = ox.NamedNode(iri)
    me = describe(iri, gid)
    sources, types, literals, out = [], [], {}, {}
    seen = 0
    for g in graph_nodes(gid):
        for quad in store.quads_for_pattern(node, None, None, g):
            seen += 1
            if seen > 5000:
                break
            src = source_of(g.value)
            if src not in sources:
                sources.append(src)
            p, o = quad.predicate.value, quad.object
            if p == RDF + "type":
                if isinstance(o, ox.NamedNode) and o.value not in types:
                    types.append(o.value)
            elif isinstance(o, ox.Literal):
                entry = literals.setdefault(p, {"p": p, "label": term_label(p, gid), "short": short(p, gid), "n": 0, "values": []})
                entry["n"] += 1
                value = {"v": o.value, "dt": short(o.datatype.value) if o.datatype else None, "lang": o.language, "src": src}
                if len(entry["values"]) < 8 and value not in entry["values"]:
                    entry["values"].append(value)
            elif isinstance(o, ox.NamedNode):
                entry = out.setdefault(p, {"p": p, "label": term_label(p, gid), "short": short(p, gid), "n": 0, "items": []})
                entry["n"] += 1
                if len(entry["items"]) < per and o.value not in [i["id"] for i in entry["items"]]:
                    entry["items"].append(describe(o.value, gid))
    incoming = []
    for p, n in select("SELECT ?p (COUNT(*) AS ?n) WHERE { ?s ?p <%s> } GROUP BY ?p ORDER BY DESC(?n)" % iri, gid)[:14]:
        incoming.append({"p": p, "label": term_label(p, gid), "short": short(p, gid), "n": int(n),
                         "items": neighbours(iri, gid, p, "in", 0, per)})
    return {"node": me, "sources": sources,
            "types": [{"id": t, "short": short(t, gid), "label": class_label(t, gid)} for t in types],
            "literals": sorted(literals.values(), key=lambda e: e["short"]),
            "out": sorted(out.values(), key=lambda e: e["short"]), "in": incoming}


def neighbours(iri, gid, predicate, direction, offset, limit):
    node, pred = ox.NamedNode(iri), ox.NamedNode(predicate)
    items, skipped = [], 0
    for g in graph_nodes(gid):
        pattern = (node, pred, None, g) if direction == "out" else (None, pred, node, g)
        for quad in store.quads_for_pattern(*pattern):
            other = quad.object if direction == "out" else quad.subject
            if not isinstance(other, ox.NamedNode) or other.value in [i["id"] for i in items]:
                continue
            if skipped < offset:
                skipped += 1
                continue
            items.append(describe(other.value, gid))
            if len(items) >= limit:
                return items
    return items


def search(text, gid):
    text = text.strip()
    if not text:
        return []
    if re.match(r"^(https?|urn):", text):
        try:
            return [describe(text, gid)]
        except ValueError:
            return []
    needle = text.lower().replace("\\", "\\\\").replace('"', '\\"')
    found, seen = [], set()
    for g in graph_names(gid):
        for predicate in (RDFS + "label", SKOS + "altLabel"):
            query = ('SELECT ?s ?l WHERE { GRAPH <%s> { ?s <%s> ?l FILTER(isIRI(?s) && CONTAINS(LCASE(STR(?l)), "%s")) } } LIMIT 6000'
                     % (g, predicate, needle))
            for s, l in select(query):
                if s not in seen:
                    seen.add(s)
                    found.append((len(l), l, s))
    found.sort()
    out = []
    for _, l, s in found[:40]:
        item = dict(describe(s, gid))
        item["match"] = l
        out.append(item)
    return out


# ----------------------------------------------------------------------------------------------
# the ontology view of one graph: its classes, how the data links them, and the SAWGraph side
# ----------------------------------------------------------------------------------------------
def base_stats():
    """Counts of the SAWGraph part, the same for every graph. Kept in a file next to the store."""
    def make():
        classes = {c: int(n) for c, n in select("SELECT ?c (COUNT(?s) AS ?n) WHERE { GRAPH <urn:g:base> { ?s a ?c } } GROUP BY ?c")}
        preds = {p: int(n) for p, n in select("SELECT ?p (COUNT(*) AS ?n) WHERE { GRAPH <urn:g:base> { ?s ?p ?o } } GROUP BY ?p")}
        links = []
        for s, p, o in SAW_LINKS:
            where = "GRAPH <urn:g:base> { ?s <%s> ?o . %s }" % (p, "" if s.startswith("pseudo") else "?s a <%s> ." % s)
            links.append({"from": s, "p": p, "to": o, "n": int(select("SELECT (COUNT(*) AS ?n) WHERE { %s }" % where)[0][0])})
        return {"classes": classes, "predicates": preds, "links": links}
    return on_disk("base_stats", make)


def schema(gid):
    return on_disk("schema_" + gid, lambda: build_schema(gid))


def build_schema(gid):
    ext, tdb, ns = "urn:g:extension:" + gid, "urn:g:tdb:" + gid, EXT_NS % gid
    head = "PREFIX rdf: <%s> PREFIX rdfs: <%s> PREFIX owl: <%s> " % (RDF, RDFS, OWL)
    declared = {}
    for t, kind, label, comment, dom, ran, sup in select(head + """
        SELECT ?t ?kind ?label ?comment ?dom ?ran ?sup WHERE { GRAPH <%s> {
          ?t a ?kind . FILTER(isIRI(?t) && ?kind IN (owl:Class, owl:ObjectProperty, owl:DatatypeProperty))
          OPTIONAL { ?t rdfs:label ?label } OPTIONAL { ?t rdfs:comment ?comment }
          OPTIONAL { ?t rdfs:domain ?dom FILTER(isIRI(?dom)) } OPTIONAL { ?t rdfs:range ?ran FILTER(isIRI(?ran)) }
          OPTIONAL { ?t rdfs:subClassOf ?sup FILTER(isIRI(?sup)) } } }""" % ext):
        d = declared.setdefault(t, {"kinds": set(), "label": None, "comment": None, "dom": set(), "ran": set(), "sup": set()})
        d["kinds"].add(local(kind))
        d["label"] = d["label"] or label
        d["comment"] = d["comment"] or comment
        for key, value in (("dom", dom), ("ran", ran), ("sup", sup)):
            if value:
                d[key].add(value)
    counts = {}
    for c, n in select(head + """SELECT ?c (COUNT(DISTINCT ?s) AS ?n) WHERE {
        { GRAPH <%s> { ?s a ?c } } UNION { GRAPH <%s> { ?s a ?c } } } GROUP BY ?c""" % (tdb, ext)):
        if not c.startswith((OWL, RDF, RDFS)):
            counts[c] = int(n)

    nodes, edges = {}, []

    def add_node(iri, group=None):
        if iri in nodes:
            return nodes[iri]
        d = declared.get(iri, {})
        if group is None:
            group = "bridge" if iri == SUBSTANCE else "build" if iri.startswith(ns) or iri in counts else "external"
        nodes[iri] = {"id": iri, "iri": None if iri.startswith("pseudo:") else iri, "short": short(iri, gid),
                      "label": d.get("label") or class_label(iri, gid), "comment": d.get("comment"), "group": group,
                      "n": counts.get(iri, 0), "declared": "Class" in d.get("kinds", ()), "attrs": []}
        return nodes[iri]

    for c in sorted(counts, key=lambda c: -counts[c]):
        add_node(c)
    for t, d in declared.items():
        if "Class" in d["kinds"] and (t.startswith(ns) or d["sup"]):
            add_node(t)

    # links between classes, counted in the TDB rows of this build
    used = set()
    by_pair = {}
    add_node(SUBSTANCE, "bridge")
    for c1, p, c2, n in select(head + """SELECT ?c1 ?p ?c2 (COUNT(*) AS ?n) WHERE { { SELECT DISTINCT ?s ?p ?o ?c1 ?c2 WHERE {
        GRAPH <%s> { ?s ?p ?o . ?s a ?c1 . FILTER(isIRI(?o) && ?p != rdf:type) } OPTIONAL { ?o a ?c2 } } } }
        GROUP BY ?c1 ?p ?c2""" % tdb, gid):
        used.add(p)
        if c1 in nodes:
            by_pair.setdefault((c1, p), {})[c2] = int(n)
    for (c1, p), targets in sorted(by_pair.items()):
        known = [c for c in targets if c in nodes]
        if not known:
            rest = sorted((c for c in targets if c and c not in GENERIC), key=lambda c: -targets[c])
            if rest:
                add_node(rest[0], "external")
                known = [rest[0]]
            else:
                add_node("pseudo:untyped", "pseudo")["label"] = "IRI with no class"
                known, targets = ["pseudo:untyped"], {"pseudo:untyped": max(targets.values())}
        for c2 in known:
            edges.append({"from": c1, "to": c2, "p": p, "short": short(p, gid), "label": local(p), "n": targets[c2], "kind": "data"})

    # values (literals) of each class, counted in the TDB rows
    for c1, p, n, dt in select(head + """SELECT ?c1 ?p (COUNT(*) AS ?n) (SAMPLE(DATATYPE(?o)) AS ?dt) WHERE {
        GRAPH <%s> { ?s ?p ?o . ?s a ?c1 . FILTER(isLiteral(?o)) } } GROUP BY ?c1 ?p""" % tdb):
        used.add(p)
        if c1 in nodes:
            nodes[c1]["attrs"].append({"p": p, "short": short(p, gid), "label": local(p), "n": int(n),
                                       "dt": short(dt) if dt else None, "declared": p in declared})

    # what the ontology declares and the data never uses
    unused = []
    for t, d in sorted(declared.items()):
        for sup in sorted(d["sup"]):
            if t in nodes and sup != OWL + "Thing":
                add_node(sup)
                edges.append({"from": t, "to": sup, "p": RDFS + "subClassOf", "short": "rdfs:subClassOf", "label": "subClassOf", "n": None, "kind": "subclass"})
        if "Class" in d["kinds"] or t in used or not t.startswith(ns):
            continue
        kind = "object property" if "ObjectProperty" in d["kinds"] else "datatype property"
        unused.append({"id": t, "short": short(t, gid), "label": d["label"] or local(t), "kind": kind,
                       "domain": [short(x, gid) for x in sorted(d["dom"])], "range": [short(x, gid) for x in sorted(d["ran"])]})
        if kind == "object property":
            for dom in d["dom"]:
                for ran in d["ran"]:
                    if dom in nodes and ran in nodes:
                        edges.append({"from": dom, "to": ran, "p": t, "short": short(t, gid), "label": local(t), "n": 0, "kind": "unused"})
        else:
            for dom in d["dom"]:
                if dom in nodes:
                    nodes[dom]["attrs"].append({"p": t, "short": short(t, gid), "label": local(t), "n": 0,
                                                "dt": short(sorted(d["ran"])[0]) if d["ran"] else None, "declared": True})
    for node in nodes.values():
        node["attrs"].sort(key=lambda a: a["short"])

    # the SAWGraph side, the same for every graph
    stats = base_stats()
    nodes[SUBSTANCE]["n_sawgraph"] = stats["classes"].get(SUBSTANCE, 0)
    for iri, label in SAW_CLASSES:
        node = add_node(iri, "sawgraph")
        node["label"] = label
        node["n_sawgraph"] = stats["classes"].get(iri, 0) or None
    for link in stats["links"]:
        edges.append({"from": link["from"], "to": link["to"], "p": link["p"], "short": short(link["p"]),
                      "label": local(link["p"]), "n": link["n"], "kind": "sawgraph"})

    props = [t for t, d in declared.items() if t.startswith(ns) and "Class" not in d["kinds"]]
    return {"gid": gid, "nodes": list(nodes.values()), "edges": edges, "unused": unused,
            "substance_links": sum(e["n"] for e in edges if e["kind"] == "data" and e["to"] == SUBSTANCE),
            "stats": {"classes_declared": sum(1 for t, d in declared.items() if "Class" in d["kinds"] and t.startswith(ns)),
                      "object_properties": sum(1 for t in props if "ObjectProperty" in declared[t]["kinds"]),
                      "datatype_properties": sum(1 for t in props if "DatatypeProperty" in declared[t]["kinds"]),
                      "classes_with_instances": sum(1 for c in counts if c.startswith(ns)),
                      "declared_not_used": len(unused)}}


def classes(gid):
    sch = schema(gid)
    own = [{"id": n["id"], "label": n["label"], "short": n["short"], "n": n["n"], "group": n["group"]}
           for n in sch["nodes"] if n["group"] in ("build", "bridge") and n["iri"]]
    stats = base_stats()
    saw = [{"id": c, "label": class_label(c, gid), "short": short(c, gid), "n": n, "group": "sawgraph"}
           for c, n in sorted(stats["classes"].items(), key=lambda kv: -kv[1]) if c not in GENERIC]
    return {"build": sorted(own, key=lambda c: -c["n"]), "sawgraph": saw}


def instances(cls, gid, offset, limit):
    node, items, skipped = ox.NamedNode(cls), [], 0
    for g in graph_nodes(gid):
        for quad in store.quads_for_pattern(None, RDF_TYPE, node, g):
            if not isinstance(quad.subject, ox.NamedNode) or quad.subject.value in [i["id"] for i in items]:
                continue
            if skipped < offset:
                skipped += 1
                continue
            items.append(describe(quad.subject.value, gid))
            if len(items) >= limit:
                return items
    return items


# ----------------------------------------------------------------------------------------------
# the list of graphs and the twelve questions
# ----------------------------------------------------------------------------------------------
def graph_title(gid):
    if gid == "human":
        return {"id": gid, "kind": "human", "title": "Human build", "model": "Human team", "round": 2, "seed": None}
    m = re.match(r"qwen3\.5-(\d+)b(-r2)?-s(\d)$", gid)
    size, r2, seed = m.group(1), bool(m.group(2)), int(m.group(3))
    return {"id": gid, "kind": "qwen", "model": "Qwen3.5-%sB" % size, "round": 2 if r2 else 1, "seed": seed,
            "title": "Qwen3.5-%sB, round %d, seed %d" % (size, 2 if r2 else 1, seed)}


def graphs():
    def make():
        out = []
        for gid, n in INFO["graphs"].items():
            g = graph_title(gid)
            g["triples"] = {"ontology": n["extension"], "tdb": n["tdb_data"],
                            "total": n["extension"] + n["tdb_data"] + INFO["shared"]["base"] + INFO["shared"]["contaminoso"]}
            sch = schema(gid)
            g["stats"], g["substance_links"] = sch["stats"], sch["substance_links"]
            join = ((read_json(RESULTS, "metrics_r2", gid + ".json") or {}).get("C_traversable") or {}).get("join") or {}
            # the join as the evaluation recorded it: rows linked to the SAWGraph substance node of their compound
            g["join"] = {"linked": join.get("rows_linked_to_them"), "of": join.get("rows_whose_compound_has_crosswalk_iris")}
            scored = read_json(RESULTS, "vs_human_r2", gid + ".json") or {}
            a = scored.get("A_alignment")
            g["alignment"] = {k: a[k] for k in ("recall", "precision", "f1", "human_terms", "build_terms")} if a else None
            qs = (scored.get("B_rewritten_gold_queries") or {}).get("questions", {})
            second = (scored.get("B_second_run_of_timeouts") or {}).get("questions", {})
            g["questions"] = []
            for q in SCORED_B + ["B5"]:
                rec = qs.get(q)
                if not rec:
                    continue
                score, execution = rec["score"], rec["execution"]
                if q in second and second[q].get("counts"):
                    score, execution = second[q]["score"], second[q]["execution"]
                g["questions"].append({"q": q, "label": rec["label"], "status": execution.get("status"),
                                       "exact": score["exact"], "f1": score["f1"]})
            g["exact"] = sum(x["exact"] for x in g["questions"] if x["q"] in SCORED_B)
            out.append(g)
        return {"graphs": out, "shared": INFO["shared"], "scored": SCORED_B, "prefixes": PREFIXES,
                "ext_ns": EXT_NS, "data_ns": DATA_NS,
                "not_loaded": "Nine of the 24 Qwen builds never loaded and have no graph: the six 2B builds, 4b-s2, 4b-r2-s3 and 9b-r2-s2."}
    return cached(("graphs",), make)


def answerer_files(gid, q):
    out = []
    base = os.path.join(RESULTS, "answerer_r2")
    for answerer in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        for seed in (1, 2, 3):
            if os.path.exists(os.path.join(base, answerer, gid, "%s_s%d.rq" % (q, seed))):
                out.append({"answerer": answerer, "seed": seed})
    return out


def questions(gid):
    scored = read_json(RESULTS, "vs_human_r2", gid + ".json") or {}
    recs = (scored.get("B_rewritten_gold_queries") or {}).get("questions", {})
    second = (scored.get("B_second_run_of_timeouts") or {}).get("questions", {})
    gold_run = (read_json(RESULTS, "gold_r2", "run.json") or {}).get("queries", {})
    gold_run.update((read_json(RESULTS, "gold_r2", "proposed", "run.json") or {}).get("queries", {}))
    out = []
    for number, (q, source, text) in enumerate(QUESTIONS, 1):
        item = {"n": number, "q": q, "source": source, "text": text, "answerers": answerer_files(gid, q)}
        if source == "SAWGraph":
            item["query"] = read_text(RESULTS, "sparql_r2", "sawgraph_only", q + ".rq")
            item["origin"] = "Gold query of the human team. It uses SAWGraph terms only, so it is the same on every graph."
            run = gold_run.get(q, {})
            item["recorded"] = {"status": run.get("status"), "seconds": run.get("seconds"), "rows": run.get("rows")}
            item["label"], item["missing"], item["score"] = "expressible", [], None
            item["stored"] = os.path.exists(gold_csv(q))
        else:
            rec = recs.get(q, {})
            item["query"] = read_text(RESULTS, "sparql_r2", gid, q + ".rq")
            item["origin"] = ("The human team's gold query as the rewriting script writes it for the human graph, where every term stays the same." if gid == "human" else
                              "The human team's gold query with this build's terms put in by a script (method B).")
            item["label"], item["missing"] = rec.get("label"), rec.get("missing", [])
            execution, score = rec.get("execution", {}), rec.get("score")
            if q in second:
                item["second_run"] = {"status": second[q]["execution"].get("status"), "seconds": second[q]["execution"].get("seconds"),
                                      "counts": second[q].get("counts")}
                if second[q].get("counts"):
                    score = second[q]["score"]
            item["recorded"] = {"status": execution.get("status"), "seconds": execution.get("seconds"),
                                "rows": len(execution["rows"]) if isinstance(execution.get("rows"), list) else execution.get("rows")}
            item["score"] = score
            item["stored"] = os.path.exists(os.path.join(RESULTS, "sparql_r2", gid, q + ".result.csv"))
        out.append(item)
    return out


def gold_csv(q):
    return os.path.join(RESULTS, "gold_r2", "proposed" if q in PROPOSED else "", q + ".csv")


def stored_result(gid, q):
    if q in ("S1", "S2", "S3"):
        return read_csv(gold_csv(q))
    return read_csv(RESULTS, "sparql_r2", gid, q + ".result.csv")


# ----------------------------------------------------------------------------------------------
# user queries: run in a worker process so that they can be stopped
# ----------------------------------------------------------------------------------------------
def encode(term):
    if term is None:
        return None
    if isinstance(term, ox.NamedNode):
        return {"t": "iri", "v": term.value}
    if isinstance(term, ox.Literal):
        return {"t": "lit", "v": term.value, "dt": term.datatype.value if term.datatype else None, "lang": term.language}
    if isinstance(term, ox.BlankNode):
        return {"t": "bnode", "v": term.value}
    return {"t": "lit", "v": str(term), "dt": None, "lang": None}


def worker_main(store_path, conn):
    worker_store = ox.Store.read_only(store_path)
    conn.send("ready")
    while True:
        try:
            job = conn.recv()
        except EOFError:
            return
        started = time.time()
        try:
            nodes = [ox.NamedNode(g) for g in job["graphs"]]
            result = worker_store.query(job["query"], default_graph=nodes, named_graphs=nodes)
            out = {"status": "ok", "truncated": False}
            if isinstance(result, ox.QuerySolutions):
                out["kind"], out["variables"], out["rows"] = "select", [v.value for v in result.variables], []
                for row in result:
                    if len(out["rows"]) >= job["max_rows"]:
                        out["truncated"] = True
                        break
                    out["rows"].append([encode(v) for v in row])
            elif isinstance(result, ox.QueryBoolean):
                out["kind"], out["variables"] = "ask", ["answer"]
                out["rows"] = [[{"t": "lit", "v": "true" if bool(result) else "false", "dt": XSD + "boolean", "lang": None}]]
            else:
                out["kind"], out["variables"], out["rows"] = "construct", ["subject", "predicate", "object"], []
                for triple in result:
                    if len(out["rows"]) >= job["max_rows"]:
                        out["truncated"] = True
                        break
                    out["rows"].append([encode(triple.subject), encode(triple.predicate), encode(triple.object)])
        except Exception as error:            # a syntax error or an evaluation error goes back to the page
            out = {"status": "error", "error": "%s: %s" % (type(error).__name__, error)}
        out["seconds"] = round(time.time() - started, 2)
        conn.send(out)


class Workers:
    """Processes that hold the store open. One runs one query at a time and is killed on a timeout."""

    def __init__(self, store_path, limit=3):
        self.store_path, self.limit = store_path, limit
        self.ctx = mp.get_context("spawn")
        self.idle, self.running, self.lock = [], {}, threading.Lock()
        self.idle.append(self.start())

    def start(self):
        parent, child = self.ctx.Pipe()
        proc = self.ctx.Process(target=worker_main, args=(self.store_path, child), daemon=True)
        proc.start()
        child.close()
        return proc, parent

    def run(self, job_id, job, timeout):
        with self.lock:
            if len(self.running) >= self.limit:
                return {"status": "error", "error": "Three queries are already running. Stop one or wait."}
            worker = self.idle.pop() if self.idle else None
            self.running[job_id] = {"cancel": False}
        try:
            proc, conn = worker or self.start()
            started = time.time()
            conn.send(job)      # a new process says "ready" first; that message is skipped below
            while True:
                if conn.poll(0.2):
                    try:
                        message = conn.recv()
                    except EOFError:
                        return {"status": "error", "error": "The query process stopped.", "seconds": round(time.time() - started, 1)}
                    if message == "ready":
                        continue
                    with self.lock:
                        if len(self.idle) < 2:
                            self.idle.append((proc, conn))
                        else:
                            proc.terminate()
                    return message
                state = "cancelled" if self.running[job_id]["cancel"] else "timeout" if time.time() - started > timeout else None
                if state or not proc.is_alive():
                    proc.terminate()
                    threading.Thread(target=self.refill, daemon=True).start()
                    return {"status": state or "error", "seconds": round(time.time() - started, 1), "timeout_s": timeout,
                            "error": None if state else "The query process stopped."}
        finally:
            with self.lock:
                self.running.pop(job_id, None)

    def refill(self):
        with self.lock:
            if self.idle:
                return
        worker = self.start()
        with self.lock:
            self.idle.append(worker)

    def cancel(self, job_id):
        with self.lock:
            if job_id in self.running:
                self.running[job_id]["cancel"] = True
                return True
        return False


workers = None


# ----------------------------------------------------------------------------------------------
# HTTP
# ----------------------------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "GraphBrowser/1.0"

    def log_message(self, fmt, *args):
        pass

    def send_json(self, value, status=200):
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def graph(self, args):
        gid = args.get("g", [""])[0]
        if gid not in INFO["graphs"]:
            raise KeyError("unknown graph: %r" % gid)
        return gid

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        args = urllib.parse.parse_qs(url.query)
        one = lambda name, default=None: args.get(name, [default])[0]
        try:
            if url.path == "/api/graphs":
                return self.send_json(graphs())
            if url.path == "/api/schema":
                return self.send_json(schema(self.graph(args)))
            if url.path == "/api/classes":
                return self.send_json(classes(self.graph(args)))
            if url.path == "/api/instances":
                return self.send_json({"items": instances(one("class"), self.graph(args), int(one("offset", 0)), min(int(one("limit", 12)), 100))})
            if url.path == "/api/node":
                return self.send_json(node_details(one("iri"), self.graph(args)))
            if url.path == "/api/expand":
                return self.send_json({"items": neighbours(one("iri"), self.graph(args), one("p"), one("dir", "out"),
                                                           int(one("offset", 0)), min(int(one("limit", 12)), 100))})
            if url.path == "/api/search":
                return self.send_json({"items": search(one("q", ""), self.graph(args))})
            if url.path == "/api/questions":
                return self.send_json({"questions": questions(self.graph(args))})
            if url.path == "/api/stored":
                q = one("q")
                if q not in [x[0] for x in QUESTIONS]:
                    raise KeyError("unknown question")
                return self.send_json({"result": stored_result(self.graph(args), q)})
            if url.path == "/api/gold":
                q = one("q")
                if q not in [x[0] for x in QUESTIONS]:
                    raise KeyError("unknown question")
                return self.send_json({"result": read_csv(gold_csv(q)), "proposed": q in PROPOSED})
            if url.path == "/api/answerer":
                q, answerer, seed = one("q"), one("a"), int(one("s", 1))
                if q not in [x[0] for x in QUESTIONS] or not re.match(r"^[\w.\-]+$", answerer or ""):
                    raise KeyError("unknown query")
                gid = self.graph(args)
                folder = os.path.join(RESULTS, "answerer_r2", answerer, gid)
                record = read_json(folder, "%s_s%d.json" % (q, seed)) or {}
                return self.send_json({"query": read_text(folder, "%s_s%d.rq" % (q, seed)),
                                       "score": record.get("score"), "status": (record.get("execution") or {}).get("status")})
            if url.path.startswith("/api/"):
                return self.send_json({"error": "no such endpoint"}, 404)
            return self.send_static(url.path)
        except (KeyError, ValueError, TypeError) as error:
            return self.send_json({"error": str(error)}, 400)
        except Exception as error:
            return self.send_json({"error": "%s: %s" % (type(error).__name__, error)}, 500)

    def do_POST(self):
        url = urllib.parse.urlparse(self.path)
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if url.path == "/api/query":
                gid = body.get("g")
                if gid not in INFO["graphs"]:
                    raise KeyError("unknown graph")
                timeout = max(1, min(int(body.get("timeout_s", 60)), 1800))
                job = {"graphs": graph_names(gid), "query": str(body.get("query", "")), "max_rows": MAX_ROWS}
                result = workers.run(str(body.get("id")), job, timeout)
                result["max_rows"] = MAX_ROWS
                return self.send_json(result)
            if url.path == "/api/cancel":
                return self.send_json({"cancelled": workers.cancel(str(body.get("id")))})
            return self.send_json({"error": "no such endpoint"}, 404)
        except (KeyError, ValueError, TypeError) as error:
            return self.send_json({"error": str(error)}, 400)
        except Exception as error:
            return self.send_json({"error": "%s: %s" % (type(error).__name__, error)}, 500)

    def send_static(self, path):
        name = "index.html" if path in ("", "/") else path.lstrip("/")
        full = os.path.normpath(os.path.join(STATIC, name))
        if not full.startswith(STATIC) or not os.path.isfile(full):
            return self.send_json({"error": "not found"}, 404)
        with open(full, "rb") as f:
            body = f.read()
        kind = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if kind.startswith("text/") or kind.endswith("javascript"):
            kind += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)


def main():
    global store, INFO, workers
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", default=os.path.join(HERE, "store"))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8531)
    args = ap.parse_args()
    info = read_json(args.store, "store.json")
    if not info:
        sys.exit("No store at %s. Build it first:  python app/build_store.py" % args.store)
    INFO = dict(info, store_path=args.store)
    store = ox.Store.read_only(args.store)
    workers = Workers(args.store)
    threading.Thread(target=lambda: (base_stats(), graphs()), daemon=True).start()   # warm the counts
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print("Graph browser on http://%s:%d  (%d graphs, %s triples in the store)  Ctrl+C to stop"
          % (args.host, args.port, len(INFO["graphs"]), format(INFO["quads"], ",")), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
