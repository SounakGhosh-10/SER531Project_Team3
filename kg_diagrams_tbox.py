#!/usr/bin/env python3
"""
Draw the same style of diagram for every ontology in a folder.

    python kg_diagrams.py ontologies/ -o figures/ [--abox] [--highlight-shared human_v1.ttl]

For each file it writes figures/<stem>_tbox.pdf and .svg (and _abox with --abox),
plus stats.csv, parse_errors.txt, skipped.txt, figures.tex and, with
--highlight-shared, overlap.csv.

Needs rdflib, the graphviz Python package and the Graphviz "dot" program.
"""

import argparse
import csv
import html
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import graphviz
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import OWL, RDF, RDFS, XSD
from rdflib.util import guess_format

# ---------------------------------------------------------------------------
# Styling. Everything about how a diagram looks is set here, once.
# ---------------------------------------------------------------------------

# Helvetica where it is installed, otherwise its free clone Nimbus Sans, then Arial
FONT = "Helvetica,Nimbus Sans,Arial,sans-serif"
TITLE_SIZE = "13"
CLASS_SIZE = "11"
SMALL_SIZE = "9"                 # edge labels and datatype property rows
HIGHLIGHT_COLOR = "#cfe3f7"      # the only colour in the diagrams
INDIVIDUAL_COLOR = "#e0e0e0"

GRAPH_STYLE = dict(rankdir="BT", fontname=FONT, fontsize=TITLE_SIZE, labelloc="t",
                   nodesep="0.35", ranksep="0.55")
NODE_STYLE = dict(shape="plain", fontname=FONT, fontsize=CLASS_SIZE)
EDGE_STYLE = dict(fontname=FONT, fontsize=SMALL_SIZE, arrowsize="0.8", color="black")

SUBCLASS_EDGE = dict(style="solid", arrowhead="empty")
OBJPROP_EDGE = dict(style="solid", arrowhead="normal")
RESTRICTION_EDGE = dict(style="dashed", arrowhead="normal")
TYPE_EDGE = dict(style="dotted", arrowhead="normal")

# the sample arrows of the legend (box-drawing line + triangle)
SUBCLASS_ARROW = "\u2500\u2500\u2500\u25b7"
OBJPROP_ARROW = "\u2500\u2500\u2500\u25b6"
RESTRICTION_ARROW = "\u254c\u254c\u254c\u254c\u25b6"
TYPE_ARROW = "\u2508\u2508\u2508\u2508\u25b6"

INDIVIDUAL_STYLE = dict(shape="box", style="rounded,filled", fillcolor=INDIVIDUAL_COLOR,
                        fontsize=SMALL_SIZE, margin="0.08,0.04")
ABOX_CLASS_STYLE = dict(shape="box", margin="0.1,0.05")

# isolated classes are stacked in chains of this length so flat ontologies don't
# end up as one very wide row (see layout())
CHAIN_LENGTH = 4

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


def display_name(g, term):
    """rdfs:label (English first) or the local name. Never a full IRI."""
    if isinstance(term, BNode):
        return "[anonymous]"
    for prefix, namespace in BUILTIN_NAMESPACES.items():
        if str(term).startswith(namespace):
            return f"{prefix}:{str(term)[len(namespace):]}"
    labels = [o for o in g.objects(term, RDFS.label) if isinstance(o, Literal)]
    english = sorted(str(l) for l in labels if (l.language or "").lower().startswith("en"))
    no_language = sorted(str(l) for l in labels if not l.language)
    anything = sorted(str(l) for l in labels)
    for group in (english, no_language, anything):
        if group:
            return group[0]
    return local_name(term)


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


# ---------------------------------------------------------------------------
# TBox extraction (the same for every file)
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


def extract_tbox(g):
    skipped = []          # (kind, text) for everything we could not draw

    def name(term):
        return display_name(g, term)

    # --- properties ---------------------------------------------------------
    typed_object = set(g.subjects(RDF.type, OWL.ObjectProperty))
    typed_data = set(g.subjects(RDF.type, OWL.DatatypeProperty))
    annotation_only = set(g.subjects(RDF.type, OWL.AnnotationProperty)) - typed_object - typed_data
    candidates = typed_object | typed_data | set(g.subjects(RDF.type, RDF.Property))
    # LLM output often forgets the type triple, so anything with a domain or range counts too
    candidates |= set(g.subjects(RDFS.domain)) | set(g.subjects(RDFS.range))
    candidates = sorted(p for p in candidates - annotation_only if is_named(p))

    object_props, datatype_props, untyped_props = [], [], []
    object_edges = []                 # (domain, property, range)
    attributes = defaultdict(list)    # class -> [(property, range text)]
    unattached = []                   # (property, row text)
    class_ranges = {}                 # object property -> its named class ranges
    used_as_class = set()

    for prop in candidates:
        raw_domains = sorted(g.objects(prop, RDFS.domain), key=str)
        raw_ranges = sorted(g.objects(prop, RDFS.range), key=str)
        kind = property_kind(g, prop, raw_ranges, typed_object, typed_data)

        all_domains = []
        for d in raw_domains:
            all_domains += expand_union(g, d, skipped, f"domain of {name(prop)}")
        all_domains = unique(all_domains)
        domains = [d for d in all_domains if is_named(d)]      # drops owl:Thing
        used_as_class.update(domains)
        domain_text = ", ".join(name(d) for d in all_domains) or "?"

        if kind == "datatype":
            datatype_props.append(prop)
            range_text = " | ".join(name(r) for r in raw_ranges)
            for d in domains:
                attributes[d].append((prop, range_text))
            if not domains:
                unattached.append((prop, f"{name(prop)} ({domain_text} \u2192 {range_text or '?'})"))
            continue

        all_ranges = []
        for r in raw_ranges:
            if is_datatype(g, r):
                skipped.append(("other", f"{name(prop)}: datatype range {name(r)} on an object property"))
            else:
                all_ranges += expand_union(g, r, skipped, f"range of {name(prop)}")
        all_ranges = unique(all_ranges)
        ranges = [r for r in all_ranges if is_named(r)]
        used_as_class.update(ranges)

        if kind == "object":
            object_props.append(prop)
            class_ranges[prop] = ranges
        else:
            untyped_props.append(prop)

        if kind == "object" and domains and ranges:
            object_edges += [(d, prop, r) for d in domains for r in ranges]
        else:
            range_text = ", ".join(name(r) for r in all_ranges) or "?"
            unattached.append((prop, f"{name(prop)} ({domain_text} \u2192 {range_text})"))

    # --- restrictions -------------------------------------------------------
    restriction_nodes = set(g.subjects(RDF.type, OWL.Restriction)) | set(g.subjects(OWL.onProperty))
    restriction_edges = []            # (class, label, filler class)
    attached = set()
    for cls, node in sorted(g.subject_objects(RDFS.subClassOf), key=lambda pair: (str(pair[0]), str(pair[1]))):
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

    # --- classes and subclass edges -----------------------------------------
    classes = set(g.subjects(RDF.type, OWL.Class)) | set(g.subjects(RDF.type, RDFS.Class))
    for child, parent in g.subject_objects(RDFS.subClassOf):
        classes.update([child, parent])
    classes |= used_as_class | {filler for _, _, filler in restriction_edges}
    classes = sorted(c for c in classes if is_named(c))

    subclass_edges = sorted({(child, parent) for child, parent in g.subject_objects(RDFS.subClassOf)
                             if is_named(child) and is_named(parent)})

    all_props = object_props + datatype_props + untyped_props
    return {
        "classes": classes,
        "subclass_edges": subclass_edges,
        "object_properties": object_props,
        "datatype_properties": datatype_props,
        "untyped_properties": untyped_props,
        "object_edges": sorted(object_edges),
        "attributes": dict(attributes),
        "restriction_edges": restriction_edges,
        "unattached": unattached,
        "skipped": skipped,
        "names": {term: name(term) for term in classes + all_props},
    }


def find_individuals(g, tbox):
    """individual -> set of its (non built-in) classes"""
    not_individuals = set(tbox["names"])        # the classes and properties
    individuals = {}
    for subject, cls in g.subject_objects(RDF.type):
        if not is_named(subject) or subject in not_individuals:
            continue
        if cls == OWL.NamedIndividual:
            individuals.setdefault(subject, set())
        elif is_named(cls):
            individuals.setdefault(subject, set()).add(cls)
    return individuals


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------

def esc(text):
    return html.escape(str(text), quote=False)


def box_label(title_html, rows, fill=None):
    """HTML-like label: a title cell and, below a line, one cell with the rows."""
    background = f' BGCOLOR="{fill}"' if fill else ""
    cells = f"<TR><TD>{title_html}</TD></TR>"
    if rows:
        lines = "".join(f'{esc(row)}<BR ALIGN="LEFT"/>' for row in rows)
        cells += f'<TR><TD ALIGN="LEFT" BALIGN="LEFT"><FONT POINT-SIZE="{SMALL_SIZE}">{lines}</FONT></TD></TR>'
    return f'<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="5"{background}>{cells}</TABLE>>'


def new_graph(title):
    dot = graphviz.Digraph(engine="dot")
    dot.attr("graph", label=graphviz.escape(title), **GRAPH_STYLE)
    dot.attr("node", **NODE_STYLE)
    dot.attr("edge", **EDGE_STYLE)
    return dot


def add_legend(dot, entries, reference_name=None):
    """A small legend cluster. It is one table node, with the sample arrows written
    as characters: real sample edges inside a cluster get stretched over the whole
    height of the graph by dot, which made the legend bigger than the diagram."""
    rows = ""
    for arrow, text in entries:
        rows += (f'<TR><TD ALIGN="RIGHT">{arrow}</TD>'
                 f'<TD ALIGN="LEFT">{esc(text)}</TD></TR>')
    if reference_name:
        rows += (f'<TR><TD BORDER="1" BGCOLOR="{HIGHLIGHT_COLOR}"> </TD>'
                 f'<TD ALIGN="LEFT">{esc("class also in " + reference_name)}</TD></TR>'
                 f'<TR><TD BORDER="1"> </TD>'
                 f'<TD ALIGN="LEFT">{esc("class not in " + reference_name)}</TD></TR>')
    with dot.subgraph(name="cluster_legend") as legend:
        # with rankdir=BT, dot puts a cluster label at the top when labelloc is "b"
        legend.attr(label="Legend", fontname=FONT, fontsize=SMALL_SIZE, color="gray40", labelloc="b")
        legend.node("legend", fontsize=SMALL_SIZE,
                    label=f'<<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="2" CELLPADDING="2">{rows}</TABLE>>')


def count_edges(dot, kind):
    """Count the edges of one kind in the DOT source itself."""
    return sum(1 for line in dot.body if "->" in line and f"comment={kind}" in line)


def check_edge_counts(dot, tbox, title):
    expected = {"subclass_edge": len(tbox["subclass_edges"]),
                "objprop_edge": len(tbox["object_edges"]),
                "restriction_edge": len(tbox["restriction_edges"])}
    for kind, wanted in expected.items():
        drawn = count_edges(dot, kind)
        if drawn != wanted:
            raise AssertionError(f"{title}: extracted {wanted} {kind}s but the DOT graph has {drawn}")


def draw_tbox(tbox, title, shared=None, reference_name=None):
    """shared = the classes to fill with the highlight colour (None = no highlighting)."""
    dot = new_graph(title)
    names = tbox["names"]
    ids = {cls: f"c{i}" for i, cls in enumerate(tbox["classes"])}

    for cls in tbox["classes"]:
        rows = [f"{names[prop]} : {rng}" if rng else names[prop]
                for prop, rng in tbox["attributes"].get(cls, [])]
        fill = HIGHLIGHT_COLOR if shared is not None and cls in shared else None
        dot.node(ids[cls], label=box_label(f"<B>{esc(names[cls])}</B>", rows, fill))

    for child, parent in tbox["subclass_edges"]:
        dot.edge(ids[child], ids[parent], comment="subclass_edge", **SUBCLASS_EDGE)
    for domain, prop, rng in tbox["object_edges"]:
        dot.edge(ids[domain], ids[rng], label=graphviz.escape(" " + names[prop]),
                 comment="objprop_edge", **OBJPROP_EDGE)
    for cls, label, filler in tbox["restriction_edges"]:
        dot.edge(ids[cls], ids[filler], label=graphviz.escape(" " + label),
                 comment="restriction_edge", **RESTRICTION_EDGE)

    if tbox["unattached"]:
        rows = [text for _, text in tbox["unattached"]]
        dot.node("unattached", label=box_label("<I>Unattached properties</I>", rows))

    add_legend(dot, [(SUBCLASS_ARROW, "subclass of"), (OBJPROP_ARROW, "object property"),
                     (RESTRICTION_ARROW, "restriction")],
               reference_name if shared is not None else None)
    check_edge_counts(dot, tbox, title)
    return dot


def draw_abox(g, tbox, individuals, title, max_individuals):
    shown = sorted(individuals)[:max_individuals]
    if len(individuals) > len(shown):
        title = f"{title} (first {len(shown)} of {len(individuals)} individuals)"
    dot = new_graph(title)
    ind_ids = {ind: f"i{n}" for n, ind in enumerate(shown)}
    classes = sorted({cls for ind in shown for cls in individuals[ind]})
    class_ids = {cls: f"c{n}" for n, cls in enumerate(classes)}

    for cls in classes:
        dot.node(class_ids[cls], label=f"<<B>{esc(display_name(g, cls))}</B>>", **ABOX_CLASS_STYLE)
    for ind in shown:
        dot.node(ind_ids[ind], label=graphviz.escape(display_name(g, ind)), **INDIVIDUAL_STYLE)
        for cls in sorted(individuals[ind]):
            dot.edge(ind_ids[ind], class_ids[cls], comment="type_edge", **TYPE_EDGE)
    for ind in shown:
        for prop, other in sorted(g.predicate_objects(ind), key=lambda pair: (str(pair[0]), str(pair[1]))):
            if other in ind_ids and is_named(prop):
                dot.edge(ind_ids[ind], ind_ids[other], label=graphviz.escape(" " + display_name(g, prop)),
                         comment="link_edge", **OBJPROP_EDGE)

    add_legend(dot, [(TYPE_ARROW, "rdf:type"), (OBJPROP_ARROW, "object property")])
    return dot


def layout(dot):
    # unflatten only adds invisible edges that stack isolated nodes into short
    # chains. It is applied to every graph with the same setting.
    if shutil.which("unflatten"):
        return dot.unflatten(chain=CHAIN_LENGTH)
    return dot


def write_pdf_and_svg(dot, path_without_suffix, formats=("pdf", "svg")):
    source = layout(dot)
    for fmt in formats:
        Path(f"{path_without_suffix}.{fmt}").write_bytes(source.pipe(format=fmt))


# ---------------------------------------------------------------------------
# --split-large: one diagram per top-level class
# ---------------------------------------------------------------------------

def split_by_top_class(tbox):
    """Returns [(part name, set of classes)]: one part per top-level class that has
    subclasses, and one part "other" with everything left over."""
    children = defaultdict(set)
    has_parent = set()
    for child, parent in tbox["subclass_edges"]:
        if child != parent:
            children[parent].add(child)
            has_parent.add(child)

    parts, covered = [], set()
    for root in tbox["classes"]:
        if root in has_parent or not children[root]:
            continue
        members, todo = {root}, [root]
        while todo:
            for child in children[todo.pop()]:
                if child not in members:
                    members.add(child)
                    todo.append(child)
        parts.append((tbox["names"][root], members))
        covered |= members
    leftover = set(tbox["classes"]) - covered
    if leftover:
        parts.append(("other", leftover))
    return parts


def restrict_tbox(tbox, keep):
    """The part of a tbox that lies inside a set of classes. Edges that leave the
    set are only in the full diagram."""
    part = dict(tbox)
    part["classes"] = [c for c in tbox["classes"] if c in keep]
    part["subclass_edges"] = [e for e in tbox["subclass_edges"] if e[0] in keep and e[1] in keep]
    part["object_edges"] = [e for e in tbox["object_edges"] if e[0] in keep and e[2] in keep]
    part["restriction_edges"] = [e for e in tbox["restriction_edges"] if e[0] in keep and e[2] in keep]
    part["unattached"] = []
    return part


# ---------------------------------------------------------------------------
# --highlight-shared
# ---------------------------------------------------------------------------

def normalise(name):
    return re.sub(r"[_\-\s]", "", name.lower())


def class_keys(tbox):
    return {normalise(local_name(cls)) for cls in tbox["classes"]}


# ---------------------------------------------------------------------------
# Output files
# ---------------------------------------------------------------------------

STATS_COLUMNS = ["file", "triples", "classes", "subclass_edges", "object_properties",
                 "datatype_properties", "restrictions_rendered", "restrictions_skipped",
                 "unattached_properties", "individuals",
                 # two extra columns, not in the original list
                 "object_property_edges", "other_skipped"]


def latex_escape(text):
    return re.sub(r"([_&%#$])", r"\\\1", text)


def write_figures_tex(path, figure_dir, stems, view):
    """A figure with one subfigure per file, two per row."""
    lines = ["% needs \\usepackage{graphicx} and \\usepackage{subcaption}",
             "% the extra braces in \\includegraphics keep file names with dots working",
             "\\begin{figure*}[t]", "  \\centering"]
    for i, stem in enumerate(stems):
        lines += ["  \\begin{subfigure}[t]{0.48\\textwidth}",
                  "    \\centering",
                  f"    \\includegraphics[width=\\linewidth]{{{{{figure_dir}/{stem}_{view}}}.pdf}}",
                  f"    \\caption{{{latex_escape(stem)}}}",
                  f"    \\label{{fig:{re.sub(r'[^A-Za-z0-9]+', '-', stem)}-{view}}}",
                  "  \\end{subfigure}" + ("\\hfill" if i % 2 == 0 else "")]
        if i % 2 == 1:
            lines.append("")
    lines += [f"  \\caption{{{'TBox' if view == 'tbox' else 'ABox'} diagrams.}}",
              f"  \\label{{fig:{view}-diagrams}}", "\\end{figure*}", ""]
    with open(path, "a", encoding="utf-8") as out:
        out.write("\n".join(lines) + "\n")


def get_args(argv=None):
    parser = argparse.ArgumentParser(description="Draw TBox/ABox diagrams for a folder of ontologies.")
    parser.add_argument("input", help="folder with ontology files (or one file)")
    parser.add_argument("-o", "--output", default="figures", help="output folder (default: figures)")
    parser.add_argument("--abox", action="store_true", help="also draw the individuals")
    parser.add_argument("--max-individuals", type=int, default=40,
                        help="most individuals in an ABox diagram (default: 40)")
    parser.add_argument("--highlight-shared", metavar="REF",
                        help="fill the classes that also exist in this reference file")
    parser.add_argument("--split-large", metavar="N", type=int, nargs="?", const=35, default=None,
                        help="if a graph has more than N classes (default 35), also write one PDF per top-level class")
    return parser.parse_args(argv)


def main(argv=None):
    args = get_args(argv)
    if shutil.which("dot") is None:
        sys.exit("Graphviz 'dot' is not on PATH. Install it first: 'sudo apt install graphviz', "
                 "'brew install graphviz' or 'conda install -c conda-forge graphviz'.")

    in_path, out_dir = Path(args.input), Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = find_ontology_files(in_path)
    if not files:
        sys.exit(f"No ontology files found in {in_path}")

    # the reference ontology for --highlight-shared
    reference_keys = reference_name = None
    if args.highlight_shared:
        ref_path = Path(args.highlight_shared)
        if not ref_path.exists():
            ref_path = (in_path if in_path.is_dir() else in_path.parent) / args.highlight_shared
        if not ref_path.exists():
            sys.exit(f"Reference file not found: {args.highlight_shared}")
        ref_graph, _, ref_problems = parse_file(ref_path)
        if ref_graph is None:
            sys.exit(f"Reference file {ref_path.name} does not parse: {'; '.join(ref_problems)}")
        reference_keys = class_keys(extract_tbox(ref_graph))
        reference_name = ref_path.stem

    stats_rows, overlap_rows, parse_log, skipped_log = [], [], [], []
    tbox_stems, abox_stems, seen_stems = [], [], set()

    for path in files:
        stem = path.stem if path.stem not in seen_stems else path.name.replace(".", "_")
        seen_stems.add(stem)

        g, fmt, problems = parse_file(path)
        for problem in problems:
            parse_log.append(f"{path.name}: {problem}")
        if g is None:
            print(f"{path.name}: PARSE ERROR, skipped")
            for problem in problems:
                print(f"    {problem}")
            continue
        if problems:
            print(f"{path.name}: the parser for its extension failed, parsed as {fmt} (see parse_errors.txt)")

        tbox = extract_tbox(g)
        individuals = find_individuals(g, tbox)

        shared = None
        if reference_keys is not None:
            shared = {cls for cls in tbox["classes"] if normalise(local_name(cls)) in reference_keys}
            keys = class_keys(tbox)
            overlap_rows.append({"file": path.name, "reference": reference_name,
                                 "shared": len(keys & reference_keys),
                                 "only_in_file": len(keys - reference_keys),
                                 "only_in_reference": len(reference_keys - keys)})

        dot = draw_tbox(tbox, stem, shared, reference_name)     # also checks the edge counts
        write_pdf_and_svg(dot, out_dir / f"{stem}_tbox")
        tbox_stems.append(stem)

        if args.split_large is not None and len(tbox["classes"]) > args.split_large:
            parts = split_by_top_class(tbox)
            for n, (part_name, members) in enumerate(parts, start=1):
                part_dot = draw_tbox(restrict_tbox(tbox, members), f"{stem} / {part_name}", shared, reference_name)
                safe = re.sub(r"[^A-Za-z0-9]+", "_", part_name).strip("_")
                write_pdf_and_svg(part_dot, out_dir / f"{stem}_tbox_part{n:02d}_{safe}", formats=("pdf",))
            print(f"    {path.name}: more than {args.split_large} classes, also wrote {len(parts)} part PDFs")

        if args.abox:
            if individuals:
                if len(individuals) > args.max_individuals:
                    print(f"    {path.name}: ABox diagram cut to the first {args.max_individuals} "
                          f"of {len(individuals)} individuals")
                write_pdf_and_svg(draw_abox(g, tbox, individuals, stem, args.max_individuals),
                                  out_dir / f"{stem}_abox")
                abox_stems.append(stem)
            else:
                print(f"    {path.name}: no individuals, no ABox diagram")

        restrictions_skipped = [text for kind, text in tbox["skipped"] if kind == "restriction"]
        other_skipped = [text for kind, text in tbox["skipped"] if kind == "other"]
        skipped_log += [f"{path.name}: restriction: {text}" for text in restrictions_skipped]
        skipped_log += [f"{path.name}: other: {text}" for text in other_skipped]

        row = {"file": path.name,
               "triples": len(g),
               "classes": len(tbox["classes"]),
               "subclass_edges": len(tbox["subclass_edges"]),
               "object_properties": len(tbox["object_properties"]),
               "datatype_properties": len(tbox["datatype_properties"]),
               "restrictions_rendered": len(tbox["restriction_edges"]),
               "restrictions_skipped": len(restrictions_skipped),
               "unattached_properties": len(tbox["unattached"]),
               "individuals": len(individuals),
               "object_property_edges": len(tbox["object_edges"]),
               "other_skipped": len(other_skipped)}
        stats_rows.append(row)
        print(f"{path.name}: {row['triples']} triples, {row['classes']} classes, "
              f"{row['subclass_edges']} subclass edges, {row['object_properties']} object properties "
              f"({row['object_property_edges']} edges), {row['datatype_properties']} datatype properties, "
              f"restrictions {row['restrictions_rendered']} drawn / {row['restrictions_skipped']} skipped, "
              f"{row['unattached_properties']} unattached, {row['individuals']} individuals"
              + (f", {row['other_skipped']} other things skipped" if other_skipped else ""))

    with open(out_dir / "stats.csv", "w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=STATS_COLUMNS)
        writer.writeheader()
        writer.writerows(stats_rows)
    (out_dir / "parse_errors.txt").write_text(
        "\n".join(parse_log) + "\n" if parse_log else "No parse errors.\n", encoding="utf-8")
    (out_dir / "skipped.txt").write_text(
        "\n".join(skipped_log) + "\n" if skipped_log else "Nothing skipped.\n", encoding="utf-8")
    if reference_keys is not None:
        with open(out_dir / "overlap.csv", "w", newline="", encoding="utf-8") as out:
            writer = csv.DictWriter(out, fieldnames=["file", "reference", "shared", "only_in_file", "only_in_reference"])
            writer.writeheader()
            writer.writerows(overlap_rows)

    tex_path = out_dir / "figures.tex"
    tex_path.write_text("", encoding="utf-8")
    write_figures_tex(tex_path, out_dir.as_posix().rstrip("/"), tbox_stems, "tbox")
    if abox_stems:
        write_figures_tex(tex_path, out_dir.as_posix().rstrip("/"), abox_stems, "abox")

    failed = len(files) - len(stats_rows)
    print(f"\n{len(stats_rows)} of {len(files)} files drawn, {failed} parse error(s), "
          f"{len(skipped_log)} skipped item(s). Output in {out_dir}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
