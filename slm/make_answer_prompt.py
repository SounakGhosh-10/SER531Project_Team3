"""
Build the prompt of one answerer run (method C of prompts/sol_round2_vs_human.md): one graph, one question.

    python slm/make_answer_prompt.py human T1          # print the prompt
    python slm/make_answer_prompt.py --check human qwen3.5-27b-r2-s1    # shared part identical? sizes

Shared part, the same text for every graph: the task, the question, the definitions of
build_pack/competency_questions.md, build_pack/sawgraph_example.ttl, the prefix list, and the answer
columns of slm/answer_keys.json. Build part: the graph's extension.ttl and the triples that its
tdb_data.ttl holds for three TDB rows, the same three rows for every graph. Nothing else goes in: no
mapping.json, no gold query, no gold answer, no result of any evaluation.
"""
import csv
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK = os.path.join(ROOT, "build_pack")
BUILD_MARK = "## Extension ontology (extension.ttl)"
EXTRA_PREFIXES = [("rdf", "http://www.w3.org/1999/02/22-rdf-syntax-ns#"),
                  ("kwgr", "http://stko-kwg.geog.ucsb.edu/lod/resource/"),
                  ("frs", "http://w3id.org/fio/v1/epa-frs#"),
                  ("fio", "http://w3id.org/fio/v1/fio#"),
                  ("naics", "http://w3id.org/fio/v1/naics#"),
                  ("hyf", "https://www.opengis.net/def/schema/hy_features/hyf/")]
MAX_NODE_TRIPLES = 30


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def work_dir(graph):
    return os.path.join(ROOT, "results", "work_r2", graph, graph)


def loading_graphs():
    """The human graph first, then every Qwen build that loads (round 2 ids, then round 1 ids)."""
    out = []
    for path in sorted(glob.glob(os.path.join(ROOT, "results", "metrics_r2", "*.json"))):
        name = os.path.basename(path)[:-5]
        if json.loads(read(path)).get("A_valid", {}).get("loads") and os.path.exists(os.path.join(work_dir(name), "tdb_data.ttl")):
            out.append(name)
    return sorted(out, key=lambda n: (n != "human", "-r2-" not in n, n))


def questions():
    out = {}
    for line in read(os.path.join(PACK, "competency_questions.md")).splitlines():
        m = re.match(r"^\|\s*([STB]\d)\s*\|\s*(.+?)\s*\|", line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def definitions():
    text = read(os.path.join(PACK, "competency_questions.md"))
    return text[text.index("## Definitions") + len("## Definitions"):].strip()


def prefix_list():
    seen, lines = set(), []
    for m in re.finditer(r"^@prefix\s+([\w-]*):\s*<([^>]+)>", read(os.path.join(PACK, "sawgraph_example.ttl")), re.M):
        seen.add(m.group(1))
        lines.append(f"PREFIX {m.group(1)}: <{m.group(2)}>")
    lines += [f"PREFIX {p}: <{iri}>" for p, iri in EXTRA_PREFIXES if p not in seen]
    return "\n".join(lines)


def sample_row_ids():
    """Three TDB rows, the same for every graph, chosen by a fixed rule so that they differ:
    the first Full-scale row whose compound has a SAWGraph substance and whose value has a qualifier;
    the first Bench-scale row with another process and compound; the first Pilot-scale row with a
    third process and a compound that has no SAWGraph substance. "First" is by row_id."""
    with open(os.path.join(PACK, "substance_crosswalk.csv"), newline="", encoding="utf-8") as f:
        linked = {r["tdb_form"] for r in csv.DictReader(f) if r["sawgraph_substances"].strip()}
    with open(os.path.join(ROOT, "loader", "tdb_pfas.csv"), newline="", encoding="utf-8") as f:
        rows = sorted(csv.DictReader(f), key=lambda r: r["row_id"])
    a = next(r for r in rows if r["scale"] == "Full" and r["form_of_contaminant"] in linked and r["removal_qualifier"].strip())
    b = next(r for r in rows if r["scale"] == "Bench" and r["treatmentProcess"] != a["treatmentProcess"]
             and r["form_of_contaminant"] != a["form_of_contaminant"])
    c = next(r for r in rows if r["scale"] == "Pilot" and r["treatmentProcess"] not in (a["treatmentProcess"], b["treatmentProcess"])
             and r["form_of_contaminant"] not in linked)
    return [a["row_id"], b["row_id"], c["row_id"]]


_BUILD_CACHE = {}


def build_part(graph):
    if graph in _BUILD_CACHE:
        return _BUILD_CACHE[graph]
    import rdflib
    work = work_dir(graph)
    ext = read(os.path.join(work, "extension.ttl")).strip()
    g = rdflib.Graph()
    g.parse(os.path.join(work, "tdb_data.ttl"), format="turtle")
    eg = rdflib.Graph()
    eg.parse(data=ext, format="turtle")
    row_nodes = json.loads(read(os.path.join(work, "row_nodes.json")))
    blocks = []
    for n, rid in enumerate(sample_row_ids(), 1):
        nodes = {rdflib.URIRef(x) for x in row_nodes.get(rid, []) if not x.startswith("_:")}
        sub = rdflib.Graph()
        for prefix, ns in list(eg.namespaces()) + list(g.namespaces()):
            sub.bind(prefix, ns, replace=True)
        notes = []
        for node in sorted(nodes):
            triples = list(g.triples((node, None, None)))
            if len(triples) > MAX_NODE_TRIPLES:
                keep = [t for t in triples if isinstance(t[2], rdflib.Literal) or t[2] in nodes or t[1] == rdflib.RDF.type]
                notes.append(f"# {len(triples) - len(keep)} more triples of <{node}> are left out here: they link it to other rows.")
                triples = keep
            for t in triples:
                sub.add(t)
        body = sub.serialize(format="turtle").strip() if len(sub) else "# (the loader made no triples for this row)"
        blocks.append(f"# --- TDB row {n} of 3 ---\n" + "\n".join(notes + [body]))
    text = (f"{BUILD_MARK}\n\n```turtle\n{ext}\n```\n\n"
            "## Three TDB rows as loaded (from tdb_data.ttl)\n\n"
            "These are all the triples the graph holds for three of the TDB rows. Every other row is loaded the same way.\n\n"
            "```turtle\n" + "\n\n".join(blocks) + "\n```\n")
    _BUILD_CACHE[graph] = text
    return text


def shared_part(qid):
    with open(os.path.join(ROOT, "slm", "answer_keys.json"), encoding="utf-8") as f:
        cols = json.load(f)["questions"][qid]["columns"]
    col_lines = "\n".join(f"- `?{c['name']}`: {c['meaning']}" for c in cols)
    return f"""You write SPARQL queries over an RDF knowledge graph.

The graph is one default graph with two parts:

1. SAWGraph data for the state of Maine: PFAS sampling results, samples, sample points, towns, counties, facilities, industries, S2 cells and stream flow paths. The example below shows how this part looks.
2. The PFAS rows of EPA's Drinking Water Treatability Database (TDB), loaded with the extension ontology given below. Three loaded rows are shown after it.

## Question

{qid}: {questions()[qid]}

## Definitions

{definitions()}

## SAWGraph example (sawgraph_example.ttl)

```turtle
{read(os.path.join(PACK, 'sawgraph_example.ttl')).strip()}
```

## Prefixes

```sparql
{prefix_list()}
```

The extension ontology declares its own prefixes.

## Answer columns

Your query must return exactly these columns, with these variable names:

{col_lines}

## Your task

Write one SPARQL 1.1 SELECT query that answers the question over this graph and returns exactly the answer columns. Declare every prefix the query uses. Give the query in one fenced block that starts with ```sparql. The query is run as it is, and only the last ```sparql block of your answer is used.

"""


def make_prompt(graph, qid):
    return shared_part(qid) + build_part(graph)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--check":
        graphs = args[1:] or loading_graphs()
        print("sample rows:", sample_row_ids())
        for q in questions():
            parts = {g: make_prompt(g, q) for g in graphs}
            shared = {p[:p.index(BUILD_MARK)] for p in parts.values()}
            print(q, "shared part identical:", len(shared) == 1, "| chars:", {g: len(p) for g, p in parts.items()})
    else:
        print(make_prompt(args[0], args[1]))
