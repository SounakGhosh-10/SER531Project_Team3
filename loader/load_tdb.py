"""
Shared loader: turns the TDB PFAS rows into RDF using one builder's mapping file.

Every builder (the human team and each Qwen run) hands in a folder with two files:
    builds/<builder>/extension.ttl   the ontology extension
    builds/<builder>/mapping.json    which TDB columns become which classes and properties
The format of mapping.json is in build_pack/mapping_format.md.

    pip install rdflib
    python loader/load_tdb.py builds/human --check   # validate only
    python loader/load_tdb.py builds/human           # validate, then write the data

Output, written next to the two input files:
    tdb_data.ttl        the instance data
    load_report.json    counts, errors and warnings
    row_nodes.json      for each TDB row, the nodes it produced (used by the evaluation)

Exit code 0 when there are no errors, 1 otherwise. Errors are printed one per line so they
can be handed back to a builder unchanged.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS, XSD

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEFAULT_DATA = os.path.join(HERE, "tdb_pfas.csv")
DEFAULT_CROSSWALK = os.path.join(ROOT, "build_pack", "substance_crosswalk.csv")
DEFAULT_ONTOLOGIES = [os.path.join(ROOT, "ontologies", f) for f in (
    "contaminoso__v1__contaminoso_core.ttl",
    "contaminoso__v1__contaminoso_dsstox_ext.ttl",
    "contaminoso__v1__contaminoso_materialSample_ext.ttl",
)]

NS_ROOT = "http://w3id.org/sawgraph-tdb/"
STANDARD_PREFIXES = {
    "rdf": str(RDF), "rdfs": str(RDFS), "owl": str(OWL), "xsd": str(XSD),
    "skos": "http://www.w3.org/2004/02/skos/core#", "dcterms": "http://purl.org/dc/terms/",
}
# Annotation properties anyone may use for values without declaring them.
FREE_VALUE_PROPERTIES = {STANDARD_PREFIXES["rdfs"] + p for p in ("label", "comment")} | \
    {STANDARD_PREFIXES["skos"] + p for p in ("prefLabel", "altLabel", "notation")} | \
    {STANDARD_PREFIXES["dcterms"] + p for p in ("identifier", "title", "creator", "date", "source")}
DATATYPES = {"xsd:string": XSD.string, "xsd:decimal": XSD.decimal,
             "xsd:integer": XSD.integer, "xsd:gYear": XSD.gYear}
NODE_KEYS = {"id", "class", "one_per", "label", "values", "links"}
VALUE_KEYS = {"column", "property", "datatype"}
LINK_KEYS = {"property", "node", "column", "map"}
TOP_KEYS = {"builder", "prefixes", "nodes"}
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
TEMPLATE_RE = re.compile(r"\{([^{}]+)\}")


class Checker:
    def __init__(self):
        self.errors, self.warnings = [], []

    def error(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def expand(curie, prefixes, chk, where):
    """CURIE or <full IRI> or bare http IRI -> URIRef, or None with an error recorded."""
    if not isinstance(curie, str) or not curie:
        chk.error(f"{where}: expected a CURIE such as ext:Thing, got {curie!r}")
        return None
    if curie.startswith("<") and curie.endswith(">"):
        return URIRef(curie[1:-1])
    if curie.startswith("http://") or curie.startswith("https://"):
        return URIRef(curie)
    if ":" not in curie:
        chk.error(f"{where}: {curie!r} has no prefix")
        return None
    prefix, local = curie.split(":", 1)
    ns = prefixes.get(prefix, STANDARD_PREFIXES.get(prefix))
    if ns is None:
        chk.error(f"{where}: prefix {prefix!r} in {curie!r} is not defined in \"prefixes\"")
        return None
    return URIRef(ns + local)


def load_ontology(build_dir, ontology_files, chk):
    ext_path = os.path.join(build_dir, "extension.ttl")
    ext = Graph()
    if not os.path.exists(ext_path):
        chk.error("extension.ttl: file not found")
        return None, None
    try:
        ext.parse(ext_path, format="turtle")
    except Exception as e:  # rdflib raises several exception types for bad Turtle
        chk.error(f"extension.ttl: Turtle parse error: {str(e).strip()}")
        return None, None
    given = Graph()
    for path in ontology_files:
        given.parse(path, format="turtle")
    return ext, given


def declared(graphs, kinds):
    out = set()
    for g in graphs:
        for kind in kinds:
            out |= {s for s in g.subjects(RDF.type, kind) if isinstance(s, URIRef)}
    return out


def check_extension(ext, given, builder, chk):
    ns = NS_ROOT + builder + "#"
    onts = [s for s in ext.subjects(RDF.type, OWL.Ontology)]
    if URIRef(NS_ROOT + builder) not in onts:
        chk.warn(f"extension.ttl: no owl:Ontology with IRI <{NS_ROOT + builder}>")
    given_terms = set(given.subjects())
    for s in set(ext.subjects(RDF.type, None)):
        if not isinstance(s, URIRef) or s in onts or s in given_terms:
            continue
        if not str(s).startswith(ns):
            chk.warn(f"extension.ttl: new term <{s}> is outside your namespace <{ns}>")


def check_mapping(m, columns, builder, ext, given, chk):
    """Structural and vocabulary checks. Returns the normalised node list."""
    if not isinstance(m, dict):
        chk.error("mapping.json: top level must be a JSON object")
        return []
    for k in sorted(set(m) - TOP_KEYS):
        chk.error(f"mapping.json: unknown top-level key {k!r} (allowed: builder, prefixes, nodes)")
    if m.get("builder") != builder:
        chk.error(f"mapping.json: \"builder\" must be {builder!r}, got {m.get('builder')!r}")
    prefixes = m.get("prefixes", {})
    if not isinstance(prefixes, dict):
        chk.error("mapping.json: \"prefixes\" must be an object of prefix -> namespace IRI")
        prefixes = {}
    nodes = m.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        chk.error("mapping.json: \"nodes\" must be a non-empty list")
        return []

    graphs = [g for g in (ext, given) if g is not None]
    classes = declared(graphs, [OWL.Class, RDFS.Class])
    obj_props = declared(graphs, [OWL.ObjectProperty])
    data_props = declared(graphs, [OWL.DatatypeProperty, OWL.AnnotationProperty]) | \
        {URIRef(p) for p in FREE_VALUE_PROPERTIES}
    individuals = {s for g in graphs for s in g.subjects(RDF.type, None) if isinstance(s, URIRef)}
    have_onto = ext is not None

    ids = [n.get("id") for n in nodes if isinstance(n, dict)]
    out = []
    for i, n in enumerate(nodes):
        where = f"mapping.json: nodes[{i}]"
        if not isinstance(n, dict):
            chk.error(f"{where}: must be an object")
            continue
        nid = n.get("id")
        where = f"mapping.json: node {nid!r}" if nid else where
        for k in sorted(set(n) - NODE_KEYS):
            chk.error(f"{where}: unknown key {k!r} (allowed: {', '.join(sorted(NODE_KEYS))})")
        if not isinstance(nid, str) or not ID_RE.match(nid):
            chk.error(f"{where}: \"id\" must be letters, digits or _ and start with a letter")
        elif ids.count(nid) > 1:
            chk.error(f"{where}: \"id\" is used by more than one node")

        cls = n.get("class")
        cls_list = cls if isinstance(cls, list) else [cls]
        cls_iris = []
        for c in cls_list:
            iri = expand(c, prefixes, chk, f"{where} class")
            if iri is not None:
                if have_onto and iri not in classes:
                    chk.error(f"{where}: class {c} is not declared as owl:Class in extension.ttl "
                              f"or the given ontologies")
                cls_iris.append(iri)

        per = n.get("one_per")
        if per in ("row", "substance"):
            key_cols = []
        elif isinstance(per, str) and per in columns:
            key_cols = [per]
        elif isinstance(per, list) and per and all(isinstance(c, str) and c in columns for c in per):
            key_cols = per
        else:
            chk.error(f"{where}: \"one_per\" must be \"row\", \"substance\", a column name, or a list "
                      f"of column names; got {per!r}")
            key_cols = []

        label = n.get("label")
        if label is not None:
            if not isinstance(label, str):
                chk.error(f"{where}: \"label\" must be a string template such as \"{{treatmentProcess}}\"")
                label = None
            else:
                for col in TEMPLATE_RE.findall(label):
                    if col not in columns:
                        chk.error(f"{where}: label uses unknown column {{{col}}}")

        values = []
        for j, v in enumerate(n.get("values", []) or []):
            vw = f"{where} values[{j}]"
            if not isinstance(v, dict):
                chk.error(f"{vw}: must be an object")
                continue
            for k in sorted(set(v) - VALUE_KEYS):
                chk.error(f"{vw}: unknown key {k!r} (allowed: column, property, datatype)")
            col = v.get("column")
            if col not in columns:
                chk.error(f"{vw}: unknown column {col!r}")
            prop = expand(v.get("property"), prefixes, chk, f"{vw} property")
            if prop is not None and have_onto and prop not in data_props:
                chk.error(f"{vw}: property {v.get('property')} is not declared as owl:DatatypeProperty "
                          f"in extension.ttl or the given ontologies")
            dt = v.get("datatype", "xsd:string")
            if dt not in DATATYPES:
                chk.error(f"{vw}: datatype {dt!r} is not one of {', '.join(DATATYPES)}")
            values.append((col, prop, DATATYPES.get(dt, XSD.string)))

        links = []
        for j, ln in enumerate(n.get("links", []) or []):
            lw = f"{where} links[{j}]"
            if not isinstance(ln, dict):
                chk.error(f"{lw}: must be an object")
                continue
            for k in sorted(set(ln) - LINK_KEYS):
                chk.error(f"{lw}: unknown key {k!r} (allowed: property, node, column, map)")
            prop = expand(ln.get("property"), prefixes, chk, f"{lw} property")
            if prop is not None and have_onto and prop not in obj_props:
                chk.error(f"{lw}: property {ln.get('property')} is not declared as owl:ObjectProperty "
                          f"in extension.ttl or the given ontologies")
            if "node" in ln and ("column" in ln or "map" in ln):
                chk.error(f"{lw}: give either \"node\" or \"column\" + \"map\", not both")
            elif "node" in ln:
                if ln["node"] not in ids:
                    chk.error(f"{lw}: \"node\" {ln['node']!r} is not the id of any node")
                links.append((prop, ln["node"], None, None))
            elif "column" in ln and "map" in ln:
                col, vmap = ln["column"], ln["map"]
                if col not in columns:
                    chk.error(f"{lw}: unknown column {col!r}")
                if not isinstance(vmap, dict) or not vmap:
                    chk.error(f"{lw}: \"map\" must be an object of cell value -> individual")
                    vmap = {}
                targets = {}
                for cell, ind in vmap.items():
                    iri = expand(ind, prefixes, chk, f"{lw} map[{cell!r}]")
                    if iri is not None:
                        if have_onto and iri not in individuals:
                            chk.error(f"{lw}: map[{cell!r}] -> {ind} is not declared in extension.ttl "
                                      f"or the given ontologies")
                        targets[cell] = iri
                links.append((prop, None, col, targets))
            else:
                chk.error(f"{lw}: needs \"node\", or \"column\" + \"map\"")

        out.append({"id": nid, "classes": cls_iris, "per": per, "key_cols": key_cols,
                    "label": label, "values": values, "links": links})
    return out


def slug(text):
    s = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")
    return s or "blank"


def cast(raw, dtype):
    raw = raw.strip()
    if dtype == XSD.decimal:
        Decimal(raw)
    elif dtype == XSD.integer:
        int(raw)
    elif dtype == XSD.gYear:
        if not re.fullmatch(r"\d{4}", raw):
            raise ValueError(raw)
    return Literal(raw, datatype=dtype)


def populate(nodes, rows, builder, crosswalk):
    g = Graph()
    data = Namespace(NS_ROOT + builder + "/data#")
    g.bind("data", data)
    g.bind("ext", Namespace(NS_ROOT + builder + "#"))
    subst = {r["tdb_form"]: r["sawgraph_substances"].split() for r in crosswalk}
    slugs = defaultdict(dict)  # node id -> slug -> key (to catch two keys giving one slug)
    empty, failed, per_node, unmapped = Counter(), Counter(), Counter(), Counter()
    row_nodes = {}

    def mint(nid, key):
        s = slug(key)
        seen = slugs[nid].setdefault(s, key)
        if seen != key:
            s = s + "_" + hashlib.md5(key.encode()).hexdigest()[:6]
        return data[f"{nid}.{s}"]

    for row in rows:
        made = {}
        for n in nodes:
            if n["per"] == "row":
                made[n["id"]] = [data[f"{n['id']}.{row['row_id']}"]]
            elif n["per"] == "substance":
                form = row["form_of_contaminant"]
                if not form:
                    continue
                made[n["id"]] = [URIRef(i) for i in subst.get(form, [])] or [mint(n["id"], form)]
            else:
                key = [row[c] for c in n["key_cols"]]
                if not any(key):
                    continue
                made[n["id"]] = [mint(n["id"], "|".join(key))]
        for n in nodes:
            for node in made.get(n["id"], []):
                for c in n["classes"]:
                    g.add((node, RDF.type, c))
                if n["label"]:
                    text = TEMPLATE_RE.sub(lambda mt: row.get(mt.group(1), ""), n["label"]).strip()
                    if text:
                        g.add((node, RDFS.label, Literal(text)))
                for col, prop, dtype in n["values"]:
                    raw = row.get(col, "")
                    if not raw.strip():
                        empty[col] += 1
                        continue
                    try:
                        g.add((node, prop, cast(raw, dtype)))
                    except (InvalidOperation, ValueError):
                        failed[col] += 1
                for prop, target, col, targets in n["links"]:
                    if target is not None:
                        for t in made.get(target, []):
                            g.add((node, prop, t))
                    elif row.get(col, "") in targets:
                        g.add((node, prop, targets[row[col]]))
                    elif row.get(col, "").strip():
                        unmapped[col] += 1
        for nid, lst in made.items():
            per_node[nid] += len(lst)
        row_nodes[row["row_id"]] = sorted({str(x) for lst in made.values() for x in lst})
    return g, row_nodes, empty, failed, per_node, unmapped


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build_dir")
    ap.add_argument("--check", action="store_true", help="validate only; write nothing")
    ap.add_argument("--data", default=DEFAULT_DATA)
    ap.add_argument("--crosswalk", default=DEFAULT_CROSSWALK)
    ap.add_argument("--ontologies", nargs="*", default=DEFAULT_ONTOLOGIES)
    args = ap.parse_args()

    build_dir = args.build_dir.rstrip("/\\")
    builder = os.path.basename(build_dir)
    chk = Checker()
    rows = read_csv(args.data)
    columns = list(rows[0].keys())

    ext, given = load_ontology(build_dir, args.ontologies, chk)
    if ext is not None:
        check_extension(ext, given, builder, chk)

    map_path = os.path.join(build_dir, "mapping.json")
    nodes = []
    if not os.path.exists(map_path):
        chk.error("mapping.json: file not found")
    else:
        try:
            with open(map_path, encoding="utf-8") as f:
                mapping = json.load(f)
            nodes = check_mapping(mapping, columns, builder, ext, given, chk)
        except json.JSONDecodeError as e:
            chk.error(f"mapping.json: JSON parse error: {e}")

    report = {"builder": builder, "ok": not chk.errors, "errors": chk.errors, "warnings": chk.warnings}
    if not chk.errors and not args.check:
        g, row_nodes, empty, failed, per_node, unmapped = populate(nodes, rows, builder, read_csv(args.crosswalk))
        g.serialize(os.path.join(build_dir, "tdb_data.ttl"), format="turtle")
        with open(os.path.join(build_dir, "row_nodes.json"), "w", encoding="utf-8") as f:
            json.dump(row_nodes, f)
        used = {c for n in nodes for c in n["key_cols"]} | \
            {c for n in nodes for c, _, _ in n["values"]} | \
            {c for n in nodes if n["label"] for c in TEMPLATE_RE.findall(n["label"])} |             {c for n in nodes for _, _, c, _ in n["links"] if c}
        if any(n["per"] == "substance" for n in nodes):
            used.add("form_of_contaminant")
        report.update({
            "rows": len(rows), "triples": len(g), "nodes_per_mapping_node": dict(per_node),
            "empty_cells_skipped": dict(empty), "cells_failed_datatype": dict(failed),
            "cells_not_in_map": dict(unmapped),
            "columns_used": sorted(used), "columns_unused": [c for c in columns if c not in used],
        })
        for col, n in failed.items():
            chk.warn(f"{n} cells in column {col!r} did not fit the declared datatype and were skipped")
        for col, n in unmapped.items():
            chk.warn(f"{n} cells in column {col!r} had a value missing from the link's \"map\" and were skipped")
    if not args.check:
        with open(os.path.join(build_dir, "load_report.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

    for e in chk.errors:
        print("ERROR", e)
    for w in chk.warnings:
        print("WARNING", w)
    if chk.errors:
        print(f"{len(chk.errors)} error(s); nothing loaded.")
        sys.exit(1)
    if args.check:
        print("Mapping and extension are valid.")
    else:
        print(f"Loaded {report['rows']} rows -> {report['triples']} triples in {build_dir}/tdb_data.ttl")


if __name__ == "__main__":
    main()
