#!/usr/bin/env python3
"""
One diagram per knowledge graph: the class hierarchy and the individuals together.

    python kg_diagrams.py ontologies/ -o figures/ --style style.yaml [--drawio] [--max-individuals 40]

Writes figures/<stem>.pdf and .svg (and .drawio with --drawio), plus stats.csv,
parse_errors.txt, skipped.txt, truncated.txt and figures.tex.
All colours, fonts and sizes come from style.yaml.

Needs rdflib, pyyaml, the graphviz Python package and the Graphviz "dot" program.
"""

import argparse
import csv
import html
import json
import re
import shutil
import sys
import textwrap
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

import graphviz
import yaml
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import OWL, RDF, RDFS, XSD
from rdflib.util import guess_format

# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

ONTOLOGY_SUFFIXES = {".ttl", ".rdf", ".owl", ".xml", ".jsonld", ".json", ".nt", ".n3", ".owx"}
FALLBACK_FORMATS = ["turtle", "xml", "json-ld", "nt"]


def find_ontology_files(path):
    if path.is_file():
        return [path]
    return sorted(p for p in path.iterdir()
                  if p.is_file() and p.suffix.lower() in ONTOLOGY_SUFFIXES)


def looks_like_owl_xml(path):
    # OWL/XML has <Ontology> as its root element, RDF/XML has <rdf:RDF>.
    # rdflib has no OWL/XML parser, and its RDF/XML parser would read such a
    # file as nonsense triples, so we refuse it up front.
    head = path.read_bytes()[:4000].decode("utf-8", errors="replace")
    return re.search(r"<Ontology[\s>]", head) is not None and "<rdf:RDF" not in head


def describe_error(exc):
    """Parser error as 'line L, column C: message' (as far as the parser tells us)."""
    line = column = None
    if hasattr(exc, "_why") and hasattr(exc, "lines"):
        # rdflib's Turtle/N3 BadSyntax: .lines is 0-based, ._i is the offset in the text
        line = exc.lines + 1
        text = exc._str.decode("utf-8", errors="replace") if isinstance(exc._str, bytes) else exc._str
        column = exc._i - (text.rfind("\n", 0, exc._i) + 1) + 1
        message = exc._why
    elif hasattr(exc, "getLineNumber"):
        # xml.sax errors
        line, column = exc.getLineNumber(), exc.getColumnNumber() + 1
        message = exc.getMessage()
    elif getattr(exc, "lineno", None):
        # json errors
        line, column = exc.lineno, getattr(exc, "colno", None)
        message = getattr(exc, "msg", str(exc))
    else:
        message = str(exc)
        found = re.search(r":(\d+):(\d+):", message)
        if found:
            line, column = int(found.group(1)), int(found.group(2))
    message = " ".join(str(message).split())[:300]
    where = f"line {line if line is not None else '?'}, column {column if column is not None else '?'}"
    return f"{where}: {type(exc).__name__}: {message}"


def parse_file(path):
    """Try the parser for the file extension, then the others.

    Returns (graph, format, problems). graph is None when nothing could read
    the file. problems is a list of lines for parse_errors.txt. The file is
    never changed or repaired.
    """
    if looks_like_owl_xml(path):
        return None, None, ["OWL/XML syntax: rdflib cannot parse it. Convert the file to "
                            "RDF/XML or Turtle first (Protege: Save as, or ROBOT convert)."]
    guessed = guess_format(str(path))
    formats = ([guessed] if guessed else []) + [f for f in FALLBACK_FORMATS if f != guessed]
    problems = []
    for fmt in formats:
        g = Graph()
        try:
            g.parse(str(path), format=fmt)
        except Exception as exc:
            fallback = "" if fmt == guessed else "fallback "
            problems.append(f"{fallback}{fmt} parser: {describe_error(exc)}")
            continue
        if fmt != guessed and len(g) == 0:
            problems.append(f"fallback {fmt} parser: read the file but found 0 triples")
            continue
        if problems:
            problems.append(f"NOTE: parsed as {fmt} instead, and drawn from that")
        return g, fmt, problems
    return None, None, problems


# ---------------------------------------------------------------------------
# Names and small helpers
# ---------------------------------------------------------------------------

BUILTIN_NAMESPACES = {"rdf": str(RDF), "rdfs": str(RDFS), "owl": str(OWL), "xsd": str(XSD)}
OTHER_LITERAL_TYPES = {RDFS.Literal, RDF.langString, RDF.PlainLiteral, RDF.XMLLiteral,
                       RDF.HTML, OWL.real, OWL.rational}


def is_builtin(term):
    return str(term).startswith(tuple(BUILTIN_NAMESPACES.values()))


def is_named(term):
    """A real IRI that is not an rdf/rdfs/owl/xsd term (so not owl:Thing either)."""
    return isinstance(term, URIRef) and not is_builtin(term)


def is_datatype(g, term):
    if not isinstance(term, URIRef):
        return False
    return (str(term).startswith(str(XSD)) or term in OTHER_LITERAL_TYPES
            or (term, RDF.type, RDFS.Datatype) in g)


def local_name(iri):
    return re.split(r"[#/:]", str(iri).rstrip("#/"))[-1]


def namespace_of(iri):
    """Everything up to the last # or /."""
    found = re.match(r"^(.*[#/])", str(iri))
    return found.group(1) if found else str(iri)


def split_words(name):
    """PhysicalLocationIdentifier -> Physical Location Identifier"""
    name = re.sub(r"[_\-]+", " ", name)
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", name)
    return " ".join(name.split())


def curie(term):
    """xsd:string style name for built-in terms, None for everything else."""
    for prefix, namespace in BUILTIN_NAMESPACES.items():
        if str(term).startswith(namespace):
            return f"{prefix}:{str(term)[len(namespace):]}"
    return None


def display_name(g, term):
    """rdfs:label (English first) or the local name split into words. Never a full IRI."""
    if isinstance(term, BNode):
        return "[blank node]"
    if curie(term):
        return curie(term)
    labels = [o for o in g.objects(term, RDFS.label) if isinstance(o, Literal)]
    english = sorted(str(l) for l in labels if (l.language or "").lower().startswith("en"))
    no_language = sorted(str(l) for l in labels if not l.language)
    anything = sorted(str(l) for l in labels)
    for group in (english, no_language, anything):
        if group:
            return group[0]
    return split_words(local_name(term))


def datatype_name(term):
    return curie(term) or local_name(term)


def expand_union(g, node, skipped, where):
    """A domain/range value as a list of IRIs. owl:unionOf gives one IRI per member."""
    if isinstance(node, URIRef):
        return [node]
    union = g.value(node, OWL.unionOf)
    if union is None:
        skipped.append(("other", f"{where} is an anonymous class that is not a union"))
        return []
    try:
        members = list(Collection(g, union))
    except ValueError:
        skipped.append(("other", f"{where}: broken owl:unionOf list"))
        return []
    for member in members:
        if not isinstance(member, URIRef):
            skipped.append(("other", f"{where}: anonymous member inside owl:unionOf"))
    return [m for m in members if isinstance(m, URIRef)]


def unique(items):
    return list(dict.fromkeys(items))


def by_text(items):
    return sorted(items, key=lambda item: tuple(str(part) for part in item) if isinstance(item, tuple) else str(item))


# ---------------------------------------------------------------------------
# Extraction (the same rules for every file)
# ---------------------------------------------------------------------------

def property_kind(g, prop, raw_ranges, typed_object, typed_data):
    if prop in typed_data:
        return "datatype"
    if prop in typed_object:
        return "object"
    if any(is_datatype(g, r) for r in raw_ranges):
        return "datatype"
    if raw_ranges:
        return "object"
    return "untyped"      # rdf:Property (or nothing) and no range: we can't tell


def read_restriction(g, cls, node, class_ranges):
    """Returns (edge label, filler class) or (None, reason it can't be drawn)."""
    who = display_name(g, cls)
    prop = g.value(node, OWL.onProperty)
    if not isinstance(prop, URIRef):
        return None, f"{who}: restriction without a named owl:onProperty"
    prop_name = display_name(g, prop)
    who = f"{who}, on {prop_name}"

    facets = []
    for filler in g.objects(node, OWL.someValuesFrom):
        facets.append((f"\u2203 {prop_name}", filler))
    for filler in g.objects(node, OWL.allValuesFrom):
        facets.append((f"\u2200 {prop_name}", filler))

    exact = g.value(node, OWL.cardinality) or g.value(node, OWL.qualifiedCardinality)
    low = g.value(node, OWL.minCardinality) or g.value(node, OWL.minQualifiedCardinality)
    high = g.value(node, OWL.maxCardinality) or g.value(node, OWL.maxQualifiedCardinality)
    if exact is not None or low is not None or high is not None:
        low = exact if exact is not None else (low if low is not None else "0")
        high = exact if exact is not None else (high if high is not None else "*")
        filler = g.value(node, OWL.onClass)
        if filler is None:
            # unqualified cardinality has no filler, so point at the property's range
            ranges = class_ranges.get(prop, [])
            filler = ranges[0] if len(ranges) == 1 else None
        facets.append((f"{prop_name} [{low}..{high}]", filler))

    for other in (OWL.hasValue, OWL.hasSelf):
        if g.value(node, other) is not None:
            facets.append((display_name(g, other), "unsupported"))

    if not facets:
        return None, f"{who}: no someValuesFrom, allValuesFrom or cardinality"
    if len(facets) > 1:
        return None, f"{who}: more than one kind of restriction on the same node"
    label, filler = facets[0]
    if filler == "unsupported":
        return None, f"{who}: {label} restrictions are not drawn"
    if filler is None:
        return None, f"{who}: cardinality without owl:onClass, and the property has no single class range to point at"
    if isinstance(filler, BNode):
        return None, f"{who}: the filler is an anonymous class"
    if is_datatype(g, filler):
        return None, f"{who}: the filler is a datatype ({display_name(g, filler)})"
    if not is_named(filler):
        return None, f"{who}: the filler is {display_name(g, filler)}"
    return label, filler


def extract_kg(g):
    """Everything the diagram is made of, as plain lists of IRIs and tuples."""
    skipped = []          # (kind, text) for everything we could not draw

    def name(term):
        return display_name(g, term)

    # --- properties: needed to find classes, and drawn when there are no individuals
    typed_object = set(g.subjects(RDF.type, OWL.ObjectProperty))
    typed_data = set(g.subjects(RDF.type, OWL.DatatypeProperty))
    annotation_only = set(g.subjects(RDF.type, OWL.AnnotationProperty)) - typed_object - typed_data
    properties = typed_object | typed_data | set(g.subjects(RDF.type, RDF.Property))
    # LLM output often forgets the type triple, so anything with a domain or range counts too
    properties |= set(g.subjects(RDFS.domain)) | set(g.subjects(RDFS.range))
    properties = sorted(p for p in properties - annotation_only if is_named(p))

    class_property_edges = []     # (domain class, property, range class)
    class_datatype_edges = []     # (domain class, property, datatype)
    unplaced_properties = []      # no domain or no range: nowhere to draw them
    class_ranges = {}             # object property -> its named class ranges
    used_as_class = set()

    for prop in properties:
        raw_ranges = sorted(g.objects(prop, RDFS.range), key=str)
        kind = property_kind(g, prop, raw_ranges, typed_object, typed_data)
        domains = []
        for d in sorted(g.objects(prop, RDFS.domain), key=str):
            domains += expand_union(g, d, skipped, f"domain of {name(prop)}")
        domains = [d for d in unique(domains) if is_named(d)]      # drops owl:Thing
        used_as_class.update(domains)

        if kind == "datatype":
            datatypes = [r for r in raw_ranges if isinstance(r, URIRef)]
            class_datatype_edges += [(d, prop, r) for d in domains for r in datatypes]
            if not domains or not datatypes:
                unplaced_properties.append(prop)
            continue

        ranges = []
        for r in raw_ranges:
            if is_datatype(g, r):
                skipped.append(("other", f"{name(prop)}: datatype range {name(r)} on an object property"))
            else:
                ranges += expand_union(g, r, skipped, f"range of {name(prop)}")
        ranges = [r for r in unique(ranges) if is_named(r)]
        used_as_class.update(ranges)
        if kind == "object":
            class_ranges[prop] = ranges
        if kind == "object" and domains and ranges:
            class_property_edges += [(d, prop, r) for d in domains for r in ranges]
        else:
            unplaced_properties.append(prop)

    # --- restrictions
    restriction_nodes = set(g.subjects(RDF.type, OWL.Restriction)) | set(g.subjects(OWL.onProperty))
    restriction_edges = []        # (class, label, filler class)
    attached = set()
    for cls, node in by_text(g.subject_objects(RDFS.subClassOf)):
        if node not in restriction_nodes:
            if isinstance(node, BNode):
                skipped.append(("other", f"{name(cls)}: subClassOf an anonymous class that is not a restriction"))
            continue
        attached.add(node)
        if not is_named(cls):
            skipped.append(("restriction", "restriction on an anonymous or built-in class"))
            continue
        label, filler = read_restriction(g, cls, node, class_ranges)
        if label is None:
            skipped.append(("restriction", filler))
        else:
            restriction_edges.append((cls, label, filler))
    for node in restriction_nodes - attached:
        skipped.append(("restriction", "restriction that is not a direct rdfs:subClassOf of a class "
                        "(for example inside owl:equivalentClass or owl:intersectionOf)"))

    # --- classes: declared ones plus everything that is used as a class
    classes = set(g.subjects(RDF.type, OWL.Class)) | set(g.subjects(RDF.type, RDFS.Class))
    for child, parent in g.subject_objects(RDFS.subClassOf):
        classes.update([child, parent])
    classes |= set(g.objects(None, RDF.type))
    classes |= used_as_class | {filler for _, _, filler in restriction_edges}
    classes = sorted(c for c in classes if is_named(c))
    class_set = set(classes)

    subclass_edges = sorted({(child, parent) for child, parent in g.subject_objects(RDFS.subClassOf)
                             if is_named(child) and is_named(parent)})

    # --- individuals: owl:NamedIndividual, or anything whose rdf:type is a class
    individuals = set()
    type_edges = []               # (individual or class, class)
    for subject, cls in by_text(g.subject_objects(RDF.type)):
        if isinstance(subject, Literal) or (isinstance(subject, URIRef) and is_builtin(subject)):
            continue
        if subject in properties:
            if cls in class_set:
                skipped.append(("other", f"{name(subject)} is a property with rdf:type {name(cls)}, not drawn"))
            continue
        if subject not in class_set and (cls == OWL.NamedIndividual or cls in class_set):
            individuals.add(subject)
        if cls in class_set:
            # a class that is also an instance of another class keeps its class box
            type_edges.append((subject, cls))
    individuals = by_text(individuals)
    drawable = set(individuals) | class_set

    # --- what the individuals say
    object_edges = []             # (individual, property, individual or class)
    data_edges = []               # (individual, property, literal)
    for ind in individuals:
        for prop, value in by_text(g.predicate_objects(ind)):
            if prop == RDF.type:
                continue
            if isinstance(value, Literal):
                if not is_builtin(prop):          # rdfs:label, rdfs:comment ... are not drawn
                    data_edges.append((ind, prop, value))
            elif value in drawable:
                object_edges.append((ind, prop, value))
            elif not is_builtin(prop):            # rdfs:isDefinedBy, rdfs:seeAlso ... are annotations

                skipped.append(("other", f"{name(ind)} {name(prop)}: the value is not an individual "
                                         f"or class in this file ({name(value)})"))

    sub_properties = {}           # property -> names of its parents
    for prop, parent in g.subject_objects(RDFS.subPropertyOf):
        if is_named(parent):
            sub_properties.setdefault(prop, []).append(name(parent))

    return {
        "classes": classes,
        "declared_classes": [c for c in classes
                             if (c, RDF.type, OWL.Class) in g or (c, RDF.type, RDFS.Class) in g],
        "individuals": individuals,
        "subclass_edges": subclass_edges,
        "restriction_edges": restriction_edges,
        "type_edges": type_edges,
        "object_edges": object_edges,
        "data_edges": data_edges,
        "class_property_edges": sorted(class_property_edges),
        "class_datatype_edges": sorted(class_datatype_edges),
        "unplaced_properties": unplaced_properties,
        "sub_properties": {prop: sorted(parents) for prop, parents in sub_properties.items()},
        "skipped": skipped,
    }


def most_connected(kg, max_individuals):
    """Returns (kept, cut). When there are too many individuals, the ones with the
    most links to other individuals and literals are kept."""
    links = Counter()
    individuals = set(kg["individuals"])
    for source, _, target in kg["object_edges"]:
        links[source] += 1
        if target in individuals:
            links[target] += 1
    for source, _, _ in kg["data_edges"]:
        links[source] += 1
    ranked = sorted(kg["individuals"], key=lambda ind: (-links[ind], str(ind)))
    return ranked[:max_individuals], ranked[max_individuals:]


# ---------------------------------------------------------------------------
# Style
# ---------------------------------------------------------------------------

def load_style(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def style_for_file(style, stem, kg):
    """The namespace -> colour table for one file, including its local namespace."""
    override = (style.get("files") or {}).get(stem) or {}
    namespaces = list(override.get("namespaces") or []) + list(style["namespaces"])

    def configured(iri):
        return any(str(iri).startswith(ns["prefix"]) for ns in namespaces)

    local = override.get("local_namespace")
    if not local:
        # the most common namespace among the classes defined in the file
        pool = [c for c in kg["declared_classes"] if not configured(c)]
        pool = pool or [c for c in kg["classes"] if not configured(c)]
        counts = Counter(namespace_of(c) for c in pool)
        if counts:
            local = sorted(counts, key=lambda ns: (-counts[ns], ns))[0]
    return {"namespaces": namespaces, "local_namespace": local}


def class_colours(iri, file_style, style):
    for ns in file_style["namespaces"]:
        if str(iri).startswith(ns["prefix"]):
            return ns
    if file_style["local_namespace"] and str(iri).startswith(file_style["local_namespace"]):
        return style["local"]
    return style["external"]


# ---------------------------------------------------------------------------
# The diagram: a plain list of nodes and a plain list of edges
# ---------------------------------------------------------------------------

def literal_parts(literal, max_chars):
    """(value text, datatype text) e.g. ('1984', '<xsd:gYear>')"""
    value = " ".join(str(literal).split())
    if len(value) > max_chars:
        value = value[:max_chars - 3] + "..."
    if literal.datatype is not None:
        return value, f"<{datatype_name(literal.datatype)}>"
    if literal.language:
        return value, f"@{literal.language}"
    return value, ""


def build_diagram(g, kg, kept, file_style, style):
    nodes, edges, ids = [], [], {}

    def add_node(key, **fields):
        ids[key] = f"n{len(nodes)}"
        nodes.append(dict(id=ids[key], **fields))

    def add_edge(source, target, kind, label, note=""):
        edges.append(dict(id=f"e{len(edges)}", source=ids[source], target=ids[target],
                          kind=kind, label=label, note=note))

    def property_label(prop):
        parents = kg["sub_properties"].get(prop)
        return display_name(g, prop), (f"sub-property of {', '.join(parents)}" if parents else "")

    for cls in kg["classes"]:
        colours = class_colours(cls, file_style, style)
        add_node(cls, kind="class", text=display_name(g, cls), fill=colours["fill"],
                 border=colours["border"], legend=colours["legend"])
    for ind in kg["individuals"]:
        if ind in kept:
            add_node(ind, kind="individual", text=display_name(g, ind), fill=style["individual"]["fill"],
                     border=style["individual"]["border"], legend=style["individual"]["legend"])

    for child, parent in kg["subclass_edges"]:
        add_edge(child, parent, "subclass", style["edges"]["subclass_label"])
    for cls, label, filler in kg["restriction_edges"]:
        add_edge(cls, filler, "restriction", label)
    for subject, cls in kg["type_edges"]:
        if subject in ids:
            add_edge(subject, cls, "type", style["edges"]["type_label"])
    for source, prop, target in kg["object_edges"]:
        if source in ids and target in ids:
            add_edge(source, target, "object", *property_label(prop))
    for n, (source, prop, literal) in enumerate(kg["data_edges"]):
        if source in ids:
            value, datatype = literal_parts(literal, style["literal"]["max_chars"])
            add_node(("literal", n), kind="literal", text=value, datatype=datatype)
            add_edge(source, ("literal", n), "data", *property_label(prop))

    if not kg["individuals"]:
        # no instance data: show the properties between the classes instead
        for domain, prop, rng in kg["class_property_edges"]:
            add_edge(domain, rng, "class_property", *property_label(prop))
        for n, (domain, prop, datatype) in enumerate(kg["class_datatype_edges"]):
            add_node(("datatype", n), kind="datatype", text="", datatype=datatype_name(datatype))
            add_edge(domain, ("datatype", n), "class_datatype", *property_label(prop))

    # legend: only the categories that are in this diagram, in the order of style.yaml
    order = [ns["legend"] for ns in file_style["namespaces"]]
    order += [style["local"]["legend"], style["external"]["legend"], style["individual"]["legend"]]
    present = {}
    for node in nodes:
        if node["kind"] in ("class", "individual"):
            present[node["legend"]] = (node["fill"], node["border"])
    legend = [(text, *present[text]) for text in unique(order) if text in present]
    return {"nodes": nodes, "edges": edges, "legend": legend}


def expected_counts(kg, kept, cut):
    """How many nodes and edges of each kind the diagram must have, worked out
    from the extraction alone."""
    cut = set(cut)
    no_individuals = not kg["individuals"]
    data_edges = sum(1 for source, _, _ in kg["data_edges"] if source not in cut)
    return {
        "class": len(kg["classes"]),
        "individual": len(kept),
        "literal": data_edges,
        "datatype": len(kg["class_datatype_edges"]) if no_individuals else 0,
        "subclass": len(kg["subclass_edges"]),
        "restriction": len(kg["restriction_edges"]),
        "type": sum(1 for subject, _ in kg["type_edges"] if subject not in cut),
        "object": sum(1 for source, _, target in kg["object_edges"] if source not in cut and target not in cut),
        "data": data_edges,
        "class_property": len(kg["class_property_edges"]) if no_individuals else 0,
        "class_datatype": len(kg["class_datatype_edges"]) if no_individuals else 0,
    }


NODE_KINDS = ["class", "individual", "literal", "datatype"]
EDGE_KINDS = ["subclass", "restriction", "type", "object", "data", "class_property", "class_datatype"]


def check_counts(expected, counted, where):
    for kind in NODE_KINDS + EDGE_KINDS:
        if counted.get(kind, 0) != expected[kind]:
            raise AssertionError(f"{where}: expected {expected[kind]} {kind} but found {counted.get(kind, 0)}")


# ---------------------------------------------------------------------------
# Graphviz (PDF and SVG)
# ---------------------------------------------------------------------------

LABEL_PADDING = 4     # points of empty space around an edge label


def esc(text):
    return html.escape(str(text), quote=False)


def font_tag(text, size, colour=None):
    colour = f' COLOR="{colour}"' if colour else ""
    return f'<FONT POINT-SIZE="{size}"{colour}>{text}</FONT>'


def literal_html(node, style):
    lit = style["literal"]
    parts = []
    if node["text"]:
        parts.append(font_tag(esc(node["text"]), lit["fontsize"], lit["color"]))
    if node["datatype"]:
        parts.append(font_tag(esc(node["datatype"]), lit["fontsize"], lit["datatype_color"]))
    return "<<B>" + " ".join(parts) + "</B>>"


def title_and_legend_html(title, note, legend, style):
    """The graph label: title, then a column of coloured boxes. As the graph label
    it always sits in the top-left corner and never overlaps the diagram."""
    rows = f'<TR><TD ALIGN="LEFT"><B>{font_tag(esc(title), style["title"]["fontsize"])}</B></TD></TR>'
    if note:
        rows += f'<TR><TD ALIGN="LEFT">{font_tag(esc(note), style["legend"]["fontsize"])}</TD></TR>'
    for text, fill, border in legend:
        rows += (f'<TR><TD BORDER="1" STYLE="ROUNDED" BGCOLOR="{fill}" COLOR="{border}">'
                 f'{font_tag(esc(text), style["legend"]["fontsize"])}</TD></TR>')
    return f'<<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="5" CELLPADDING="4">{rows}</TABLE>>'


def to_dot(diagram, title, style, note=""):
    """note is a line under the title, used to say that individuals were cut."""
    lay, edge_style, node_style = style["layout"], style["edges"], style["node"]
    dot = graphviz.Digraph(engine="dot")
    dot.attr("graph", rankdir=lay["rankdir"], splines=lay["splines"], nodesep=str(lay["nodesep"]),
             ranksep=str(lay["ranksep"]), bgcolor="white", fontname=style["font"],
             label=title_and_legend_html(title, note, diagram["legend"], style), labelloc="t", labeljust="l")
    dot.attr("node", fontname=style["font"], fontsize=str(node_style["fontsize"]),
             fontcolor=node_style["fontcolor"])
    dot.attr("edge", fontname=style["font"], fontsize=str(edge_style["fontsize"]),
             color=edge_style["color"], arrowsize=str(edge_style["arrowsize"]))

    for node in diagram["nodes"]:
        if node["kind"] in ("class", "individual"):
            lines = textwrap.wrap(node["text"], node_style["wrap_chars"]) or [" "]
            dot.node(node["id"], label="<" + "<BR/>".join(esc(line) for line in lines) + ">",
                     shape="box", style="rounded,filled", fillcolor=node["fill"], color=node["border"],
                     penwidth=str(node_style["penwidth"]), margin="0.12,0.07",
                     comment=f"{node['kind']}_node")
        else:
            dot.node(node["id"], label=literal_html(node, style), shape="plain",
                     comment=f"{node['kind']}_node")

    # with ortho, dot only keeps edge labels that are given as xlabel
    label_key = "xlabel" if lay["splines"] == "ortho" else "label"
    for edge in diagram["edges"]:
        label = esc(edge["label"])
        if edge["note"]:
            label += "<BR/>" + font_tag(esc(edge["note"]), edge_style["sub_property_fontsize"],
                                        edge_style["sub_property_color"])
        # the one-cell table only gives the text some room, so it does not touch the line
        label = f'<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="0" CELLPADDING="{LABEL_PADDING}"><TR><TD>{label}</TD></TR></TABLE>'
        attrs = {label_key: f"<{label}>", "comment": f"{edge['kind']}_edge",
                 "arrowhead": "empty" if edge["kind"] == "subclass" else "normal"}
        if edge["kind"] in ("data", "class_datatype"):
            attrs["color"] = edge_style["data_property_color"]
        if edge["kind"] == "restriction":
            attrs["style"] = "dashed"
        dot.edge(edge["source"], edge["target"], **attrs)
    return dot


def count_in_dot(dot):
    counted = Counter()
    for line in dot.body:
        found = re.search(r"comment=(\w+)_(node|edge)\b", line)
        if found:
            counted[found.group(1)] += 1
    return counted


def layout(dot, style):
    # unflatten only adds invisible edges that stack nodes without any edge into
    # short columns, so a flat ontology is not one very wide row
    if shutil.which("unflatten"):
        return dot.unflatten(chain=style["layout"]["chain"])
    return dot


# ---------------------------------------------------------------------------
# draw.io
# ---------------------------------------------------------------------------

def read_positions(laid_out):
    """Node boxes as Graphviz placed them, in draw.io coordinates (y grows downwards).
    Returns ({node id: (x, y, width, height)}, (page width, page height), legend corner)."""
    data = json.loads(laid_out.pipe(format="json"))
    _, _, page_width, page_height = [float(v) for v in data["bb"].split(",")]
    boxes = {}
    for obj in data.get("objects", []):
        if "pos" not in obj:
            continue
        x, y = [float(v) for v in obj["pos"].split(",")]
        width, height = float(obj["width"]) * 72, float(obj["height"]) * 72
        boxes[obj["name"]] = (x - width / 2, page_height - y - height / 2, width, height)
    # the graph label (title + legend) is centred on "lp"
    label_x, label_y = [float(v) for v in data["lp"].split(",")]
    corner = (label_x - float(data["lwidth"]) * 72 / 2, page_height - label_y - float(data["lheight"]) * 72 / 2)
    return boxes, (page_width, page_height), corner


def drawio_edge_style(edge, source_box, target_box, style):
    edge_style = style["edges"]
    colour = edge_style["data_property_color"] if edge["kind"] in ("data", "class_datatype") else edge_style["color"]
    text = (f"edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor={colour};"
            f"fontSize={edge_style['fontsize']};fontFamily={style['drawio_font']};fontColor=#000000;"
            f"labelBackgroundColor=#ffffff;")
    text += "endArrow=block;endFill=0;" if edge["kind"] == "subclass" else "endArrow=block;endFill=1;"
    if edge["kind"] == "restriction":
        text += "dashed=1;"
    # leave the box on the side that faces the other box, like in the PDF
    if target_box[1] + target_box[3] <= source_box[1]:        # target is above
        text += "exitX=0.5;exitY=0;exitDx=0;exitDy=0;entryX=0.5;entryY=1;entryDx=0;entryDy=0;"
    elif source_box[1] + source_box[3] <= target_box[1]:      # target is below
        text += "exitX=0.5;exitY=1;exitDx=0;exitDy=0;entryX=0.5;entryY=0;entryDx=0;entryDy=0;"
    return text


def to_drawio(diagram, title, note, boxes, page, corner, style):
    """The same nodes and edges as an mxGraph XML tree (uncompressed .drawio)."""
    font, node_style, lit = style["drawio_font"], style["node"], style["literal"]
    mxfile = ElementTree.Element("mxfile", host="app.diagrams.net")
    page_element = ElementTree.SubElement(mxfile, "diagram", name=title, id="kg")
    model = ElementTree.SubElement(page_element, "mxGraphModel", dx="800", dy="600", grid="1", gridSize="10",
                                   guides="1", tooltips="1", connect="1", arrows="1", fold="1", page="1",
                                   pageScale="1", pageWidth=str(round(page[0])), pageHeight=str(round(page[1])),
                                   math="0", shadow="0")
    root = ElementTree.SubElement(model, "root")
    ElementTree.SubElement(root, "mxCell", id="0")
    ElementTree.SubElement(root, "mxCell", id="1", parent="0")

    def add_vertex(cell_id, value, cell_style, x, y, width, height):
        cell = ElementTree.SubElement(root, "mxCell", id=cell_id, value=value, style=cell_style,
                                      vertex="1", parent="1")
        ElementTree.SubElement(cell, "mxGeometry", x=f"{x:.1f}", y=f"{y:.1f}", width=f"{width:.1f}",
                               height=f"{height:.1f}", **{"as": "geometry"})

    def box_style(fill, border, size):
        return (f"rounded=1;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={border};"
                f"strokeWidth={node_style['penwidth']};fontColor={node_style['fontcolor']};"
                f"fontFamily={font};fontSize={size};")

    # title and legend, where Graphviz put the graph label
    x, y = corner
    add_vertex("title", esc(title),
               f"text;html=1;align=left;verticalAlign=middle;fontStyle=1;fontFamily={font};"
               f"fontSize={style['title']['fontsize']};", x + 5, y + 5, 300, 20)
    top = y + 32
    if note:
        add_vertex("note", esc(note), f"text;html=1;align=left;verticalAlign=middle;fontFamily={font};"
                   f"fontSize={style['legend']['fontsize']};", x + 5, top - 4, 300, 18)
        top += 20
    for n, (text, fill, border) in enumerate(diagram["legend"]):
        add_vertex(f"legend{n}", esc(text), box_style(fill, border, style["legend"]["fontsize"]),
                   x + 5, top + n * 27, 110, 22)

    for node in diagram["nodes"]:
        if node["kind"] in ("class", "individual"):
            value = esc(node["text"])
            cell_style = box_style(node["fill"], node["border"], node_style["fontsize"])
        else:
            value = esc(node["text"])
            if node["datatype"]:
                value += f' <font color="{lit["datatype_color"]}">{esc(node["datatype"])}</font>'
            cell_style = (f"text;html=1;align=center;verticalAlign=middle;fontStyle=1;"
                          f"fontColor={lit['color']};fontFamily={font};fontSize={lit['fontsize']};")
        add_vertex(node["id"], value.strip(), cell_style + f"kgKind={node['kind']};", *boxes[node["id"]])

    for edge in diagram["edges"]:
        value = esc(edge["label"])
        if edge["note"]:
            value += (f'<br><font color="{style["edges"]["sub_property_color"]}" '
                      f'style="font-size: {style["edges"]["sub_property_fontsize"]}px">{esc(edge["note"])}</font>')
        cell_style = drawio_edge_style(edge, boxes[edge["source"]], boxes[edge["target"]], style)
        cell = ElementTree.SubElement(root, "mxCell", id=edge["id"], value=value,
                                      style=cell_style + f"kgKind={edge['kind']};",
                                      edge="1", parent="1", source=edge["source"], target=edge["target"])
        ElementTree.SubElement(cell, "mxGeometry", relative="1", **{"as": "geometry"})
    return mxfile


def count_in_drawio(mxfile):
    counted = Counter()
    for cell in mxfile.iter("mxCell"):
        found = re.search(r"kgKind=(\w+);", cell.get("style", ""))
        if found:
            counted[found.group(1)] += 1
    return counted


# ---------------------------------------------------------------------------
# Output files
# ---------------------------------------------------------------------------

STATS_COLUMNS = ["file", "triples", "classes", "individuals", "subclass_edges", "type_edges",
                 "object_property_edges", "data_property_edges", "restrictions_drawn",
                 "restrictions_skipped", "individuals_truncated", "namespaces_found",
                 # extra columns, not in the original list
                 "class_level_property_edges", "class_level_datatype_edges",
                 "edges_cut_with_individuals", "properties_not_drawn", "other_skipped"]


def latex_escape(text):
    return re.sub(r"([_&%#$])", r"\\\1", text)


def write_figures_tex(path, stems):
    lines = ["% needs \\usepackage{graphicx}; point \\graphicspath at the figures folder,",
             "% for example \\graphicspath{{figures/}}",
             "% the extra braces in \\includegraphics keep file names with dots working", ""]
    for stem in stems:
        lines += ["\\begin{figure}[t]",
                  "  \\centering",
                  f"  \\includegraphics[width=\\linewidth]{{{{{stem}}}.pdf}}",
                  f"  \\caption{{{latex_escape(stem)}}}",
                  f"  \\label{{fig:{re.sub(r'[^A-Za-z0-9]+', '-', stem)}}}",
                  "\\end{figure}", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def namespaces_found(kg, file_style, style):
    """'<namespace> [legend name]' for every namespace that has a class in the file."""
    found = {}
    for cls in kg["classes"]:
        colours = class_colours(cls, file_style, style)
        namespace = colours.get("prefix") or namespace_of(cls)
        found[namespace] = colours["legend"]
    return "; ".join(f"{namespace} [{legend}]" for namespace, legend in sorted(found.items()))


def get_args(argv=None):
    parser = argparse.ArgumentParser(description="One diagram per knowledge graph, all in the same style.")
    parser.add_argument("input", help="folder with one file per model (or one file)")
    parser.add_argument("-o", "--output", default="figures", help="output folder (default: figures)")
    parser.add_argument("--style", default=str(Path(__file__).with_name("style.yaml")),
                        help="style file (default: style.yaml next to this script)")
    parser.add_argument("--drawio", action="store_true", help="also write a .drawio file per model")
    parser.add_argument("--max-individuals", type=int, default=40,
                        help="most individuals in one diagram (default: 40)")
    return parser.parse_args(argv)


def main(argv=None):
    args = get_args(argv)
    if shutil.which("dot") is None:
        sys.exit("Graphviz 'dot' is not on PATH. Install it first: 'sudo apt install graphviz', "
                 "'brew install graphviz' or 'conda install -c conda-forge graphviz'.")
    style = load_style(args.style)
    in_path, out_dir = Path(args.input), Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = find_ontology_files(in_path)
    if not files:
        sys.exit(f"No ontology files found in {in_path}")

    stats_rows, parse_log, skipped_log, truncated_log, drawn_stems = [], [], [], [], []
    seen_stems = set()

    for path in files:
        stem = path.stem if path.stem not in seen_stems else path.name.replace(".", "_")
        seen_stems.add(stem)

        g, fmt, problems = parse_file(path)
        parse_log += [f"{path.name}: {problem}" for problem in problems]
        if g is None:
            print(f"{path.name}: PARSE ERROR, skipped")
            for problem in problems:
                print(f"    {problem}")
            continue
        if problems:
            print(f"{path.name}: the parser for its extension failed, parsed as {fmt} (see parse_errors.txt)")

        kg = extract_kg(g)
        kept, cut = most_connected(kg, args.max_individuals)
        file_style = style_for_file(style, stem, kg)
        diagram = build_diagram(g, kg, set(kept), file_style, style)
        expected = expected_counts(kg, kept, cut)

        note = f"{len(kept)} of {len(kg['individuals'])} individuals shown" if cut else ""
        dot = to_dot(diagram, stem, style, note)
        check_counts(expected, count_in_dot(dot), f"{path.name} (DOT)")
        laid_out = layout(dot, style)
        for fmt in ("pdf", "svg"):
            (out_dir / f"{stem}.{fmt}").write_bytes(laid_out.pipe(format=fmt))
        if args.drawio:
            mxfile = to_drawio(diagram, stem, note, *read_positions(laid_out), style)
            check_counts(expected, count_in_drawio(mxfile), f"{path.name} (draw.io)")
            ElementTree.indent(mxfile)
            ElementTree.ElementTree(mxfile).write(out_dir / f"{stem}.drawio", encoding="utf-8",
                                                  xml_declaration=True)
        drawn_stems.append(stem)

        # --- bookkeeping
        found = {kind: len(kg[key]) for kind, key in
                 [("type", "type_edges"), ("object", "object_edges"), ("data", "data_edges")]}
        edges_cut = sum(found[kind] - expected[kind] for kind in found)
        if cut:
            names = ", ".join(display_name(g, ind) for ind in cut)
            truncated_log.append(f"{path.name}: kept the {len(kept)} most connected of {len(kg['individuals'])} "
                                 f"individuals; {edges_cut} of their edges are not drawn; cut: {names}")
            print(f"    {path.name}: {len(cut)} of {len(kg['individuals'])} individuals cut (see truncated.txt)")

        restrictions_skipped = [text for kind, text in kg["skipped"] if kind == "restriction"]
        other_skipped = [text for kind, text in kg["skipped"] if kind == "other"]
        skipped_log += [f"{path.name}: restriction: {text}" for text in restrictions_skipped]
        skipped_log += [f"{path.name}: other: {text}" for text in other_skipped]

        # properties that the diagram does not show: without a domain or range, or
        # (when the file has individuals) declared between classes only
        not_drawn = set(kg["unplaced_properties"])
        if kg["individuals"]:
            not_drawn |= {prop for _, prop, _ in kg["class_property_edges"] + kg["class_datatype_edges"]}
            not_drawn -= {prop for _, prop, _ in kg["object_edges"] + kg["data_edges"]}
        if not_drawn:
            names = ", ".join(sorted(display_name(g, prop) for prop in not_drawn))
            why = ("declared but not used by any individual" if kg["individuals"]
                   else "no domain or no range")
            skipped_log.append(f"{path.name}: properties not drawn ({why}): {names}")

        no_individuals = not kg["individuals"]
        row = {"file": path.name,
               "triples": len(g),
               "classes": len(kg["classes"]),
               "individuals": len(kg["individuals"]),
               "subclass_edges": len(kg["subclass_edges"]),
               "type_edges": found["type"],
               "object_property_edges": found["object"],
               "data_property_edges": found["data"],
               "restrictions_drawn": len(kg["restriction_edges"]),
               "restrictions_skipped": len(restrictions_skipped),
               "individuals_truncated": len(cut),
               "namespaces_found": namespaces_found(kg, file_style, style),
               "class_level_property_edges": len(kg["class_property_edges"]) if no_individuals else 0,
               "class_level_datatype_edges": len(kg["class_datatype_edges"]) if no_individuals else 0,
               "edges_cut_with_individuals": edges_cut,
               "properties_not_drawn": len(not_drawn),
               "other_skipped": len(other_skipped)}
        stats_rows.append(row)
        print(f"{path.name}: {row['triples']} triples, {row['classes']} classes, {row['individuals']} individuals"
              f" ({row['individuals_truncated']} cut), edges: {row['subclass_edges']} subclass, "
              f"{row['type_edges']} type, {row['object_property_edges']} object property, "
              f"{row['data_property_edges']} data property; restrictions {row['restrictions_drawn']} drawn / "
              f"{row['restrictions_skipped']} skipped; {row['properties_not_drawn']} properties not drawn"
              + (f"; no individuals, so {row['class_level_property_edges']} class-to-class and "
                 f"{row['class_level_datatype_edges']} class-to-datatype property edges drawn" if no_individuals else "")
              + (f"; {row['other_skipped']} other things skipped" if other_skipped else ""))

    with open(out_dir / "stats.csv", "w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=STATS_COLUMNS)
        writer.writeheader()
        writer.writerows(stats_rows)
    for name, lines, empty in [("parse_errors.txt", parse_log, "No parse errors."),
                               ("skipped.txt", skipped_log, "Nothing skipped."),
                               ("truncated.txt", truncated_log, "No individuals cut.")]:
        (out_dir / name).write_text("\n".join(lines or [empty]) + "\n", encoding="utf-8")
    write_figures_tex(out_dir / "figures.tex", drawn_stems)

    print(f"\n{len(stats_rows)} of {len(files)} files drawn, {len(files) - len(stats_rows)} parse error(s), "
          f"{len(skipped_log)} line(s) in skipped.txt. Output in {out_dir}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
