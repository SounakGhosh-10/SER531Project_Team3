"""
Method B of prompts/sol_round2_vs_human.md: rewrite the gold queries of T1 to T4 and B1 to B5 for one build.

    python slm/port_query.py human                 # positive control: the human build itself
    python slm/port_query.py qwen3.5-27b-r2-s1     # one build
    python slm/port_query.py --all                 # the human build and every Qwen build that loads

A gold query touches the TDB side only in a few ways: it takes a row, reads a column of that row
(its value, or a test against a constant), and follows the row to its substance node. This script
holds each gold query with those places left open and fills them from the build's mapping.json:
the place of a human term is taken by the build's term that carries the same TDB column, or the
same link between node kinds. The SAWGraph side, the filters, the aggregation and the shape of the
query stay as they are in the ground-truth file (the human team's file, or results/gold_r2/proposed/
for B3 and B5). A test "column = constant" keeps the form of the gold queries: the constant stands
in the triple pattern (the build's individual, or the literal as the loader writes it for the
build's datatype). The SAWGraph label of the substance and the ordering are kept where the gold
query has them (B2, B3, B4). Display columns that need TDB terms and are not answer columns in
slm/answer_keys.json (process and study nodes, counts, author and year in T2) are left out for
every build.

How a column is found in a build (read from mapping.json, never from the data or from any answer):
  literal   a "values" entry for the column on a node kind
  label     a node kind whose label template is exactly "{column}"
  map       a "links" entry with that column and a map to individuals (tests against a constant;
            the value itself only if every individual has an rdfs:label equal to its cell value)
  node      only for a test "the compound is X" in a build that gives its substance nodes no name:
            the row's substance node (one_per "substance") is one of the SAWGraph IRIs that
            build_pack/substance_crosswalk.csv lists for X. Used only when no literal or label
            carries form_of_contaminant, and only if the crosswalk lists an IRI for X.
The node kind must be reachable from the row's node over the mapping's links. A step from a node
that is shared by many rows is taken only if it leads to one node (the target's key columns are a
function of the source's key columns in loader/tdb_pfas.csv); otherwise the step would mix rows.
No string parsing and no other column is used to stand in for a missing one.

Label per build and question:
  expressible         every place could be filled
  one property short  one condition could not be filled; the query is written without it and scored
  not expressible     an answer column or a join cannot be filled, or two or more conditions; no
                      query is written and the question scores 0

Writes results/sparql_r2/<builder>/<ID>.rq and results/sparql_r2/<builder>/port.json. Running and
scoring is done by slm/exec_answers.py ported.
"""
import csv
import json
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "results", "sparql_r2")
HUMAN_QUERIES = os.path.join("/scratch", os.environ.get("USER", ""), "human-build-v2", "builds", "human", "queries")
PROPOSED = os.path.join(ROOT, "results", "gold_r2", "proposed")
RDFS_LABEL = "<http://www.w3.org/2000/01/rdf-schema#label>"
PREDEFINED = {"rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#", "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
              "owl": "http://www.w3.org/2002/07/owl#", "xsd": "http://www.w3.org/2001/XMLSchema#",
              "skos": "http://www.w3.org/2004/02/skos/core#", "dcterms": "http://purl.org/dc/terms/"}
SAW_PREFIXES = """PREFIX coso:    <http://w3id.org/coso/v1/contaminoso#>
PREFIX me_egad: <http://w3id.org/sawgraph/v1/me-egad#>
PREFIX kwg-ont: <http://stko-kwg.geog.ucsb.edu/lod/ontology/>
PREFIX dsstox:  <http://w3id.org/DSSTox/v1/>
PREFIX unit:    <http://qudt.org/vocab/unit/>
PREFIX fio:     <http://w3id.org/fio/v1/fio#>
PREFIX naics:   <http://w3id.org/fio/v1/naics#>
PREFIX hyf:     <https://www.opengis.net/def/schema/hy_features/hyf/>
PREFIX rdfs:    <http://www.w3.org/2000/01/rdf-schema#>
"""
QUESTIONS = ["T1", "T2", "T3", "T4", "B1", "B2", "B3", "B4", "B5"]
GOLD_FILE = {q: os.path.join(HUMAN_QUERIES, q + ".rq") for q in QUESTIONS}
GOLD_FILE["B3"] = os.path.join(PROPOSED, "B3.rq")
GOLD_FILE["B5"] = os.path.join(PROPOSED, "B5.rq")

with open(os.path.join(ROOT, "loader", "tdb_pfas.csv"), newline="", encoding="utf-8") as _f:
    TDB_ROWS = list(csv.DictReader(_f))
with open(os.path.join(ROOT, "build_pack", "substance_crosswalk.csv"), newline="", encoding="utf-8") as _f:
    CROSSWALK = {r["tdb_form"]: r["sawgraph_substances"].split() for r in csv.DictReader(_f)}


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def cut(text, start, end):
    """The part of a gold query from the line holding `start` up to (not including) the line holding `end`."""
    a = text.index(start)
    a = text.rfind("\n", 0, a) + 1
    b = text.index(end, a)
    b = text.rfind("\n", 0, b) + 1
    return text[a:b].rstrip() + "\n"


class Missing(Exception):
    pass


class Build:
    def __init__(self, graph):
        self.graph = graph
        work = os.path.join(ROOT, "results", "work_r2", graph, graph)
        self.mapping = json.loads(read(os.path.join(work, "mapping.json")))
        self.prefixes = dict(PREDEFINED, **self.mapping.get("prefixes", {}))
        self.kinds = {n["id"]: n for n in self.mapping["nodes"]}
        self.order = [n["id"] for n in self.mapping["nodes"]]
        self._labels = None
        self._ext = os.path.join(work, "extension.ttl")
        self._fd = {}

    # ---- names
    def iri(self, curie):
        if curie.startswith("<"):
            return curie
        if re.match(r"^https?://", curie):
            return f"<{curie}>"
        prefix, _, local = curie.partition(":")
        if prefix not in self.prefixes:
            raise Missing(f"prefix {prefix}: is not declared in mapping.json")
        return f"<{self.prefixes[prefix]}{local}>"

    def individual_labels(self):
        if self._labels is None:
            import rdflib
            g = rdflib.Graph()
            g.parse(self._ext, format="turtle")
            self._labels = defaultdict(set)
            for s, o in g.subject_objects(rdflib.RDFS.label):
                self._labels[f"<{s}>"].add(str(o))
        return self._labels

    # ---- structure
    def key(self, kind):
        op = self.kinds[kind]["one_per"]
        if op == "row":
            return ("row_id",)
        if op == "substance":
            return ("form_of_contaminant",)
        return (op,) if isinstance(op, str) else tuple(op)

    def per_row(self, kind):
        return self.kinds[kind]["one_per"] == "row"

    def determines(self, key_a, key_b):
        """True if the columns key_b are a function of the columns key_a over the TDB rows."""
        k = (key_a, key_b)
        if k not in self._fd:
            seen, ok = {}, True
            for r in TDB_ROWS:
                a, b = tuple(r[c] for c in key_a), tuple(r[c] for c in key_b)
                if any(not x.strip() for x in a) or any(not x.strip() for x in b):
                    continue
                if seen.setdefault(a, b) != b:
                    ok = False
                    break
            self._fd[k] = ok
        return self._fd[k]

    def steps(self, kind):
        """Links that leave or enter a node kind: (property IRI, forward?, other kind)."""
        out = []
        for k in self.order:
            for link in self.kinds[k].get("links", []):
                if "node" not in link or link["node"] not in self.kinds or link["node"] == k:
                    continue
                if k == kind:
                    out.append((link["property"], True, link["node"]))
                if link["node"] == kind:
                    out.append((link["property"], False, k))
        return out

    def paths(self, anchor):
        """Shortest admissible path from the anchor kind to every reachable kind."""
        found, frontier = {anchor: []}, [anchor]
        while frontier:
            nxt = []
            for x in frontier:
                for prop, forward, y in self.steps(x):
                    if y in found:
                        continue
                    if not (self.per_row(x) or self.determines(self.key(x), self.key(y))):
                        continue
                    found[y] = found[x] + [(prop, forward, x, y)]
                    nxt.append(y)
            frontier = nxt
        return found

    def carriers(self, column):
        out = []
        for k in self.order:
            n = self.kinds[k]
            usable = self.per_row(k) or self.determines(self.key(k), (column,))
            for v in n.get("values", []):
                if v["column"] == column and usable:
                    out.append({"kind": k, "how": "literal", "property": v["property"], "datatype": v.get("datatype")})
            if n.get("label") == "{" + column + "}" and usable:
                out.append({"kind": k, "how": "label", "property": "rdfs:label"})
            for link in n.get("links", []):
                if link.get("column") == column and "map" in link and usable:
                    out.append({"kind": k, "how": "map", "property": link["property"], "map": link["map"]})
        return out

    def substance_kinds(self):
        return [k for k in self.order if self.kinds[k]["one_per"] == "substance"]


class Row:
    """One TDB row in a query: emits the triple patterns that read its columns in this build."""
    RANK = {"literal": 0, "label": 1, "map": 2, "node": 3}

    def __init__(self, build, anchor, var, log):
        self.b, self.anchor, self.var, self.log = build, anchor, var, log
        self.paths = build.paths(anchor)
        self.vars = {anchor: f"?{var}"}
        self.lines = []
        self.n = 0
        cls = build.kinds[anchor]["class"]
        self.lines.append(f"{self.vars[anchor]} a {build.iri(cls if isinstance(cls, str) else cls[0])} .")

    def _walk(self, kind, last=None):
        """Patterns from the row's node to its node of `kind`; `last` replaces the variable of that node."""
        if kind in self.vars and last is None:
            return self.vars[kind]
        path = self.paths[kind]
        for i, (prop, forward, x, y) in enumerate(path):
            final = i == len(path) - 1
            if y in self.vars and not (final and last is not None):
                continue
            target = last if (final and last is not None) else f"?{self.var}_{y}"
            if not (final and last is not None):
                self.vars[y] = target
            s, o = (self.vars[x], target) if forward else (target, self.vars[x])
            self.lines.append(f"{s} {self.b.iri(prop)} {o} .")
        return last if last is not None else self.vars[kind]

    def _pick(self, column, need_value=False, const=None):
        options = []
        if column == "form_of_contaminant" and const is not None and CROSSWALK.get(const):
            for k in self.b.substance_kinds():
                if k in self.paths and self.paths[k]:
                    options.append((len(self.paths[k]), self.RANK["node"],
                                    {"kind": k, "how": "node", "property": "(substance node, crosswalk IRIs)", "iris": CROSSWALK[const]}))
        for c in self.b.carriers(column):
            if c["kind"] not in self.paths:
                continue
            if c["how"] == "map" and need_value:
                labels = self.b.individual_labels()
                if not all(cell in labels.get(self.b.iri(ind), ()) for cell, ind in c["map"].items()):
                    continue
            options.append((len(self.paths[c["kind"]]), self.RANK[c["how"]], c))
        if not options:
            raise Missing(column)
        c = min(options, key=lambda o: (o[1] == self.RANK["node"], o[0], o[1]))[2]
        self.log.setdefault(column, {"kind": c["kind"], "how": c["how"], "property": c["property"],
                                     "steps": len(self.paths[c["kind"]])})
        return c

    def _tmp(self):
        self.n += 1
        return f"?{self.var}_v{self.n}"

    def value(self, column, target):
        """Bind `target` to the column's value."""
        c = self._pick(column, need_value=True)
        node = self._walk(c["kind"])
        if c["how"] == "map":
            ind = self._tmp()
            self.lines.append(f"{node} {self.b.iri(c['property'])} {ind} .")
            self.lines.append(f"{ind} {RDFS_LABEL} {target} .")
        else:
            self.lines.append(f"{node} {self.b.iri(c['property'])} {target} .")

    def exists(self, column):
        self.value(column, self._tmp())

    def test(self, column, const, op="="):
        """The column equals (or, with op '!=', differs from) a constant cell value."""
        c = self._pick(column, const=const)
        node = self._walk(c["kind"])
        if c["how"] == "node":
            iris = ", ".join(f"<{i}>" for i in c["iris"])
            self.lines.append(f"FILTER({node} {'IN' if op == '=' else 'NOT IN'} ({iris}))")
            return
        if c["how"] == "map":
            if const not in c["map"]:
                raise Missing(f"{column} (the map of {c['property']} has no individual for \"{const}\")")
            term = self.b.iri(c["map"][const])
        else:
            # the literal as the shared loader writes it: plain for a label and for xsd:string, typed otherwise
            dt = c.get("datatype")
            term = f"\"{const}\"" if c["how"] == "label" or dt in (None, "xsd:string") else f"\"{const}\"^^{self.b.iri(dt)}"
        if op == "=":
            # the constant stands in the triple pattern, as in the gold queries (ext:hasScale ext:BenchScale,
            # rdfs:label "GenX"); a variable with a FILTER gives the same rows but pyoxigraph runs it 3 to 18 times slower
            self.lines.append(f"{node} {self.b.iri(c['property'])} {term} .")
        else:
            tmp = self._tmp()
            self.lines.append(f"{node} {self.b.iri(c['property'])} {tmp} .")
            self.lines.append(f"FILTER({tmp} {op} {term})")

    def substance(self, term):
        """Join the row to a substance node (a DSSTox IRI or a variable bound on the SAWGraph side)."""
        kinds = [k for k in self.b.substance_kinds() if k in self.paths and self.paths[k]]
        if not kinds:
            raise Missing("link from a TDB row to the SAWGraph substance node")
        k = min(kinds, key=lambda x: len(self.paths[x]))
        self.log.setdefault("substance node", {"kind": k, "how": "node", "steps": len(self.paths[k])})
        if term.startswith("?") and k not in self.vars:
            self.vars[k] = term                      # later columns on that node reuse the variable
            path = self.paths[k]
            for i, (prop, forward, x, y) in enumerate(path):
                if y not in self.vars:
                    self.vars[y] = f"?{self.var}_{y}"
                s, o = (self.vars[x], self.vars[y]) if forward else (self.vars[y], self.vars[x])
                self.lines.append(f"{s} {self.b.iri(prop)} {o} .")
        else:
            self._walk(k, last=term)

    def text(self, indent):
        return "\n".join(indent + line for line in self.lines) + "\n"


class Port:
    """Fills the open places of one gold query for one build and one choice of row node kind."""

    def __init__(self, build, anchor):
        self.b, self.anchor = build, anchor
        self.missing = []            # (what, role) with role "condition", "answer" or "join"
        self.log = {}

    def row(self, var, indent, spec):
        """spec: list of (role, method, args). Returns the patterns of one row; records what is missing."""
        r = Row(self.b, self.anchor, var, self.log)
        for role, method, *args in spec:
            keep = (list(r.lines), dict(r.vars), r.n)
            try:
                getattr(r, method)(*args)
            except Missing as e:
                r.lines, r.vars, r.n = keep
                if (str(e), role) not in self.missing:
                    self.missing.append((str(e), role))
        return r.text(indent)


# ---------------------------------------------------------------- the nine gold queries with open places

def q_T1(p):
    return f"""SELECT DISTINCT ?processName
WHERE {{
{p.row("r", "  ", [("condition", "test", "form_of_contaminant", "PFOS"), ("condition", "exists", "removal_raw"),
                   ("answer", "value", "treatmentProcess", "?processName")])}}}
ORDER BY ?processName
"""


def q_T2(p):
    cond = [("condition", "test", "form_of_contaminant", "PFOA"), ("condition", "test", "treatmentProcess", "Ion Exchange"),
            ("condition", "test", "scale", "Full"), ("condition", "test", "removal_type", "Percent Removal")]
    return f"""SELECT DISTINCT ?maxRemoval ?referenceNumber
WHERE {{
  {{
    SELECT (MAX(?val) AS ?maxRemoval)
    WHERE {{
{p.row("r", "      ", cond + [("answer", "value", "removal_value", "?val")])}    }}
  }}
{p.row("s", "  ", cond + [("answer", "value", "removal_value", "?maxRemoval"), ("answer", "value", "reference_number", "?referenceNumber")])}}}
"""


def q_T3(p):
    spec = [("condition", "test", "treatmentProcess", "Granular Activated Carbon"), ("condition", "test", "scale", "Full"),
            ("condition", "test", "water", "Ground Water")]
    probe = Port(p.b, p.anchor)
    probe.row("r", "", [("join", "substance", "?substance")])
    has_node = not probe.missing
    probe = Port(p.b, p.anchor)
    probe.row("r", "", ([("join", "substance", "?substance")] if has_node else []) + [("answer", "value", "form_of_contaminant", "?substanceName")])
    has_name = not probe.missing
    if not has_node and not has_name:
        p.missing.append(("form_of_contaminant", "answer"))
        return ""
    if has_node and has_name:
        body = p.row("r", "  ", spec + [("join", "substance", "?substance")])
        name = Port(p.b, p.anchor)
        text = name.row("r", "    ", [("join", "substance", "?substance"), ("answer", "value", "form_of_contaminant", "?substanceName")])
        extra = [line for line in text.splitlines() if line.strip() not in {b.strip() for b in body.splitlines()}]
        p.log.update(name.log)
        return f"""SELECT DISTINCT ?substance ?substanceName
WHERE {{
{body}  OPTIONAL {{
{chr(10).join(extra)}
  }}
}}
"""
    answer = ("join", "substance", "?substance") if has_node else ("answer", "value", "form_of_contaminant", "?substanceName")
    return f"""SELECT DISTINCT {'?substance' if has_node else '?substanceName'}
WHERE {{
{p.row("r", "  ", spec + [answer])}}}
"""


def q_T4(p):
    return f"""SELECT DISTINCT ?processName
WHERE {{
{p.row("r", "  ", [("condition", "test", "form_of_contaminant", "GenX"), ("condition", "test", "scale", "Bench"),
                   ("condition", "exists", "removal_raw"), ("answer", "value", "treatmentProcess", "?processName")])}
  # no reported result for GenX by the same process at another scale
  FILTER NOT EXISTS {{
{p.row("o", "    ", [("condition", "test", "form_of_contaminant", "GenX"), ("answer", "value", "treatmentProcess", "?processName"),
                     ("condition", "test", "scale", "Bench", "!="), ("condition", "exists", "removal_raw")])}  }}
}}
ORDER BY ?processName
"""


def q_B1(p):
    saw = cut(read(GOLD_FILE["B1"]), "?obs a coso:ContaminantObservation", "# --- TDB")
    return f"""SELECT DISTINCT ?processName
WHERE {{
  # --- SAWGraph: as in the gold query ---
{saw}
  # --- TDB ---
{p.row("r", "  ", [("join", "substance", "dsstox:DTXSID3031864"), ("condition", "test", "scale", "Full"),
                   ("condition", "test", "removal_type", "Percent Removal"), ("condition", "value", "removal_value", "?removal"),
                   ("answer", "value", "treatmentProcess", "?processName")])}  FILTER(?removal >= 90)
}}
ORDER BY ?processName
"""


def q_B2(p):
    saw = cut(read(GOLD_FILE["B2"]), "?obs coso:ofDSSToxSubstance ?substance", "# --- TDB")
    return f"""SELECT DISTINCT ?substance ?substanceName
WHERE {{
  # --- SAWGraph: as in the gold query ---
{saw}
  # --- TDB: no row at all for that substance ---
  FILTER NOT EXISTS {{
{p.row("r", "    ", [("join", "substance", "?substance")])}  }}
  OPTIONAL {{ ?substance {RDFS_LABEL} ?substanceName }}
}}
ORDER BY ?substanceName
"""


def q_B3(p):
    text = read(GOLD_FILE["B3"])
    saw = cut(text, "  {\n    SELECT DISTINCT ?substance", "# 5. No TDB row")
    return f"""SELECT DISTINCT ?substance ?substanceName
WHERE {{
{saw}  # 5. No TDB row with scale Full for that substance (no rows at all also counts)
  FILTER NOT EXISTS {{
{p.row("r", "    ", [("join", "substance", "?substance"), ("condition", "test", "scale", "Full")])}  }}
  OPTIONAL {{ ?substance {RDFS_LABEL} ?substanceName }}
}}
ORDER BY ?substanceName
"""


def q_B4(p):
    text = read(GOLD_FILE["B4"])
    top = cut(text, "  # --- Top 5 substances", "  OPTIONAL { ?substance rdfs:label ?substanceName }")
    cond = [("join", "substance", "?substance"), ("condition", "test", "scale", "Full"),
            ("condition", "test", "removal_type", "Percent Removal"), ("condition", "test", "treatmentProcess", "Granular Activated Carbon")]
    return f"""SELECT ?substance ?substanceName ?detections ?n (AVG(?v) AS ?medianPercentRemoval)
WHERE {{
{top}
  OPTIONAL {{ ?substance {RDFS_LABEL} ?substanceName }}

  OPTIONAL {{
    # --- n: number of qualifying GAC full-scale percent-removal rows ---
    {{
      SELECT ?substance (COUNT(?r) AS ?n)
      WHERE {{
{p.row("r", "        ", cond + [("answer", "value", "removal_value", "?rv")])}      }}
      GROUP BY ?substance
    }}
    # --- for each distinct value: how many rows are below it, and at or below it ---
    {{
      SELECT ?substance ?v (SUM(IF(?v2 < ?v, 1, 0)) AS ?below) (SUM(IF(?v2 <= ?v, 1, 0)) AS ?upto)
      WHERE {{
        {{
          SELECT DISTINCT ?substance ?v
          WHERE {{
{p.row("a", "            ", cond + [("answer", "value", "removal_value", "?v")])}          }}
        }}
{p.row("b", "        ", cond + [("answer", "value", "removal_value", "?v2")])}      }}
      GROUP BY ?substance ?v
    }}
    BIND(FLOOR((?n - 1) / 2) AS ?kLo)
    BIND(CEIL((?n - 1) / 2)  AS ?kHi)
    FILTER( (?below <= ?kLo && ?kLo < ?upto) || (?below <= ?kHi && ?kHi < ?upto) )
  }}
}}
GROUP BY ?substance ?substanceName ?detections ?n
ORDER BY DESC(?detections)
"""


def q_B5(p):
    text = read(GOLD_FILE["B5"])
    a = text.index("SELECT DISTINCT ?well ?substance")
    wells = cut(text[a:], "# --- the highest number of distinct detected PFAS", "# --- ... that has TDB rows ---")
    wells = wells[:wells.rstrip().rfind("}", 0, wells.rstrip().rfind("}"))]        # drop the two closing braces of the inner select
    wells = "\n".join(line[12:] if line.startswith("            ") else line for line in wells.rstrip().splitlines()) + "\n"

    def sub(indent):
        block = ("SELECT DISTINCT ?well ?substance\nWHERE {\n  {\n    SELECT DISTINCT ?well ?substance\n    WHERE {\n"
                 + "\n".join("    " + line if line else line for line in wells.splitlines()) + "\n    }\n  }\n"
                 "  # --- ... that has TDB rows ---\n  FILTER EXISTS {\n" + p.row("t", "    ", [("join", "substance", "?substance")]) + "  }\n}")
        return "\n".join(indent + line if line else line for line in block.splitlines())

    return f"""SELECT DISTINCT ?well ?processName ?covered ?needed
WHERE {{
  {{
    # for each such well and each process: the number of the well's PFAS for which the
    # process has a full-scale result of at least 90% removal
    SELECT ?well ?processName (COUNT(DISTINCT ?substance) AS ?covered)
    WHERE {{
      {{
{sub("        ")}
      }}
{p.row("r", "      ", [("join", "substance", "?substance"), ("condition", "test", "scale", "Full"),
                       ("condition", "test", "removal_type", "Percent Removal"), ("condition", "value", "removal_value", "?removal"),
                       ("answer", "value", "treatmentProcess", "?processName")])}      FILTER(?removal >= 90)
    }}
    GROUP BY ?well ?processName
  }}
  {{
    # for each such well: the number of its PFAS that have TDB rows
    SELECT ?well (COUNT(DISTINCT ?substance) AS ?needed)
    WHERE {{
      {{
{sub("        ")}
      }}
    }}
    GROUP BY ?well
  }}
  FILTER(?covered = ?needed)
}}
ORDER BY ?well ?processName
"""


TEMPLATES = {"T1": q_T1, "T2": q_T2, "T3": q_T3, "T4": q_T4, "B1": q_B1, "B2": q_B2, "B3": q_B3, "B4": q_B4, "B5": q_B5}


def port_one(build, qid):
    """Try every per-row node kind as the row's node and keep the one that leaves the least open."""
    best = None
    for anchor in [k for k in build.order if build.per_row(k)]:
        p = Port(build, anchor)
        try:
            body = TEMPLATES[qid](p)
        except Missing as e:                                    # a prefix the mapping does not declare
            p.missing.append((str(e), "join"))
            body = ""
        hard = [m for m, role in p.missing if role in ("answer", "join")]
        soft = [m for m, role in p.missing if role == "condition"]
        rank = (len(hard) > 0, len(hard) + len(soft), build.order.index(anchor))
        if best is None or rank < best[0]:
            best = (rank, anchor, p, body, hard, soft)
    if best is None:
        return {"label": "not expressible", "missing": ["no node kind with one node per row"], "method": "script"}, None
    _, anchor, p, body, hard, soft = best
    info = {"method": "script", "row_node": anchor, "found": p.log, "gold_file": os.path.relpath(GOLD_FILE[qid], ROOT)
            if GOLD_FILE[qid].startswith(ROOT) else GOLD_FILE[qid]}
    if hard or len(soft) >= 2:
        info.update(label="not expressible", missing=hard + soft)
        return info, None
    if soft:
        info.update(label="one property short", missing=soft)
    else:
        info.update(label="expressible", missing=[])
    return info, body


def port_build(graph):
    build = Build(graph)
    folder = os.path.join(OUT, graph)
    os.makedirs(folder, exist_ok=True)
    meta = {}
    for qid in QUESTIONS:
        info, body = port_one(build, qid)
        meta[qid] = info
        if body is not None:
            head = (f"# {qid} for {graph}: the ground-truth query with the build's own terms (method B).\n"
                    f"# Written by slm/port_query.py (code, no hand edits) from {os.path.basename(GOLD_FILE[qid])}"
                    f"{' in results/gold_r2/proposed' if 'proposed' in GOLD_FILE[qid] else ' of the human build'}.\n"
                    f"# Label: {info['label']}" + (f" (missing: {'; '.join(info['missing'])})" if info["missing"] else "") + "\n"
                    f"# Row node kind: {info['row_node']}\n")
            with open(os.path.join(folder, qid + ".rq"), "w", encoding="utf-8") as f:
                f.write(head + SAW_PREFIXES + "\n" + body)
        print(f"{graph} {qid}: {info['label']}" + (f" (missing: {'; '.join(info['missing'])})" if info["missing"] else "")
              + f" [row node: {info.get('row_node')}]", flush=True)
    with open(os.path.join(folder, "port.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    return meta


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--all"]:
        sys.path.insert(0, HERE)
        import make_answer_prompt as mp
        args = mp.loading_graphs()
    for g in args:
        port_build(g)
