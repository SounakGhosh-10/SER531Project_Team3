# Graph browser

Written by Claude (AI) on 6 December 2026. A small web page for looking at the graphs of this project and running SPARQL on them. It runs on your own machine. It was written after the experiment and takes no part in any score.

The page has three steps.

1. **Choose a graph.** The human build and the fifteen Qwen builds that load, each with the size of its ontology, its alignment with the human ontology and how the gold queries did on it.
2. **Inspect the graph.** Two views of the chosen graph, both drawn as nodes and links.
   - *Ontology* shows how the graph is built: the classes of the build, the links between them that the data uses (with counts), the terms that are declared and never used, and the SAWGraph classes the build has to connect to.
   - *Data* shows single nodes. Click a node to read its values and links. Double-click it to bring its neighbours into the view.
3. **Run SPARQL.** The twelve questions with the query for the chosen graph already filled in, or your own query. A second graph can be put next to the first, so the same question runs on both.

## Run it

You need the base graph file first (`base/maine_base_r2.nt.gz`, steps 1 to 3 of the setup section in the top-level `README.md`). Then, from the repository root and with the same Python environment:

```
python app/build_store.py     # once: about 1 minute, writes app/store/ (2.5 GB)
python app/server.py          # then open http://127.0.0.1:8531
```

Only `pyoxigraph` is needed besides the standard library. The first start takes about a minute more, because the counts shown in the ontology view are computed once and kept in `app/store/cache/`. `app/store/` is not in the repository.

## What a query sees

All sixteen graphs are in one Oxigraph store, each part in its own named graph:

| Named graph | Content |
|---|---|
| `urn:g:base` | SAWGraph data for Maine (10,544,900 triples), shared by all |
| `urn:g:contaminoso` | the three ContaminOSO files (674 triples), shared by all |
| `urn:g:extension:<id>` | the ontology of one build |
| `urn:g:tdb:<id>` | the TDB rows as loaded with that build's mapping |

A query on a graph has the union of the two shared graphs and that build's two graphs as its default graph, and can name those four with `GRAPH`. This is the combined graph the evaluation used: the human graph has 10,586,467 triples here as well, and the gold queries that were rerun here (questions 4, 5, 6, 8 and 11, on the human graph and on `qwen3.5-27b-s1`) return the same number of rows as the stored results. `<id>` is `human` or the name of a build, for example `qwen3.5-27b-r2-s1`. The human build is read from the copies in `submission/owl/human/`.

## Where the things on the page come from

| On the page | Source |
|---|---|
| Classes, links and counts in the two views | computed from the store when the page asks |
| Alignment score, marks of the gold queries | `results/vs_human_r2/<id>.json` |
| Query text for questions 4 to 12 | `results/sparql_r2/<id>/<question>.rq` (the gold query with the build's terms, method B) |
| Query text for questions 1 to 3 | `results/sparql_r2/sawgraph_only/` (the same on every graph) |
| Queries written by a model (method C) | `results/answerer_r2/<answerer>/<id>/` |
| Stored results | `results/sparql_r2/<id>/<question>.result.csv`, `results/gold_r2/` |
| Gold answers | `results/gold_r2/`, and `results/gold_r2/proposed/` for questions 3, 10 and 12 |

## Limits

- Some of the gold queries are slow on a laptop (questions 7, 9, 10 and 12 take two to eight minutes). The page says so, has a time limit that can be raised to 30 minutes, a Stop button, and a button that shows the stored result of the evaluation run instead.
- A result table shows at most 2,000 rows.
- The store is opened read-only. The server listens on `127.0.0.1` only and has no login, so it is for local use.
- The plain-language path is not run live. The page shows the queries that the answering models wrote in the experiment.

## Files

| File | What it is |
|---|---|
| `build_store.py` | builds `app/store/` from the base graph, ContaminOSO and the sixteen builds |
| `server.py` | the server: serves the page and answers its requests from the store |
| `static/index.html`, `static/app.js`, `static/app.css` | the page |
| `static/vendor/vis-network.min.js` | vis-network 9.1.9, which draws the node-link views (Apache 2.0 or MIT licence, unchanged) |
