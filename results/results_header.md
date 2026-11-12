# Results: human build vs. Qwen3.5 builds

Every builder did the task in `build_pack/README.md`: extend ContaminOSO (`extension.ttl`) and write a mapping (`mapping.json`) so the 3,783 TDB PFAS rows load as a graph that joins SAWGraph. This file reports how each build scores on validity (A), accuracy (B) and LLM traversability (C). It reports numbers only and draws no conclusions about the research questions. There are no gold answers yet; none of the metrics needs them.

- Builders: `human`, and `qwen3.5-<size>-s<seed>` for sizes 2b, 4b, 9b, 27b and seeds 1, 2, 3.
- Per-builder numbers: `results/metrics/<builder>.json`. Run logs: `builds/<builder>/log/` and `builds/<builder>/run.json`.
- How the runs were made, every decision and every problem: `PROGRESS.md`.
- Regenerate this file: `python slm/make_results.py`. Re-score one build: `sbatch slm/jobs/evaluate.sbatch <builder>`.

## Settings shared by all model runs

| Setting | Value |
|---|---|
| Server | vLLM 0.33.0, `--language-model-only --reasoning-parser qwen3 --dtype bfloat16 --max-model-len 131072`, no quantization |
| GPU | one NVIDIA A100 80 GB per model (see each `run.json`) |
| Thinking | on (`chat_template_kwargs: {"enable_thinking": true}`) |
| Sampling | temperature 0.6, top_p 0.95, top_k 20 (27B's `generation_config.json`; the 2B, 4B and 9B repos have none) |
| `max_tokens` | 32768 |
| Seeds | 1, 2, 3 |
| Attempts | first answer plus up to 4 repairs; feedback is the validator's error lines, unchanged |
| Reasoner | HermiT bundled with owlready2 0.51, full TDB data, unsupported datatypes ignored |
| OOPS! | not in the feedback loop (the service cannot be reached from the GPU nodes where the builds ran); run once per build during evaluation, on a CPU node that reaches it |

Where the runs differ from `prompts/sol_slm_builds.md`:

- **Sampling for 2B/4B/9B** uses 27B's values, because those repos have no `generation_config.json` (user's decision, 12 Nov 2026).
- **`--max-model-len` is 131072**, not 65536, so that five attempts fit (user's decision, 12 Nov 2026).
- **Two attempts did not get the full `max_tokens`.** In `qwen3.5-2b-s1` and `qwen3.5-2b-s3`, attempts 2 to 4 each produced a 32,768-token answer that stayed in the history, so attempt 5 started with about 122,000 prompt tokens and vLLM stopped it at the 131,072-token context after 8,795 and 8,383 output tokens. All other attempts of all runs had the full 32,768.
- **OOPS! is not in the feedback loop** (see the table above), so no build received OOPS! pitfalls as feedback.
- **HermiT ignores unsupported datatypes**, because it otherwise rejects `xsd:gYear`, which `mapping_format.md` offers.

`attempt_<k>_feedback.txt` is written after every failed attempt, including the fifth; the fifth one was never sent.

## What the columns mean

**A. Valid**

| Column | Meaning |
|---|---|
| Parses | `extension.ttl` parses as Turtle and `mapping.json` parses as JSON |
| Loader errors | Number of `ERROR` lines from `python loader/load_tdb.py <build> --check` |
| Loads | The loader produced `tdb_data.ttl`. Builds that do not load have no B or C scores. |
| Consistent (HermiT) | HermiT on `extension.ttl` + the three ContaminOSO files + `tdb_data.ttl`. `n/a` = not run because the build does not load (a reasoner error or timeout would also read `n/a`; none occurred). The status is in the metrics file. |
| OOPS! critical / important / minor | Number of distinct pitfalls of each importance level that the OOPS! REST service reports for `extension.ttl`. `n/a` = there is no `extension.ttl` that parses, so nothing could be sent (the service answered for every build that has one). |
| Attempts used | Model builds only: 1 to 5 |
| Passed loop | Model builds only: an attempt passed every check |
| New classes / object props / datatype props / individuals | Declared in `extension.ttl` and not present in the ContaminOSO files. `n/a` = no `extension.ttl` that parses. |
| ContaminOSO terms reused | Distinct terms declared in the three ContaminOSO files that `extension.ttl` or `mapping.json` refers to |

**B. Accurate** (fidelity to the source rows)

Recall is measured on 200 TDB rows drawn with seed 531 (`random.Random(531).sample` over `r0001`…`r3783`), the same rows for every build. For each row, the row's nodes (`row_nodes.json`) plus everything within 2 hops of them in `tdb_data.ttl` are collected (edges in either direction; a literal is an end point, not a way through), together with the `rdfs:label` / `skos:prefLabel` of those nodes from `tdb_data.ttl` and `extension.ttl`. A source fact counts as recovered when:

| Fact | Recovered when the collected set contains |
|---|---|
| Compound | one of the form's crosswalk IRIs, or a literal or label equal to `form_of_contaminant` |
| Process | a literal or label equal to `treatmentProcess` |
| Removal value | a literal with a numeric datatype equal to `removal_value` (rows that have one) |
| Scale, Water | a literal or label equal to the cell (a mapped individual counts through its label) |

Blank cells are not counted. "Recall overall" is recovered facts over applicable facts. Because shared nodes (a process, a study) connect many rows, the 2-hop set of a row can contain other rows' values; "Recall overall (outgoing edges only)" is the same measure following edges only from subject to object, which is stricter.

| Column | Meaning |
|---|---|
| Columns unused | Number of TDB columns the mapping never uses (`load_report.json`) |
| Cells failed datatype | Cells skipped because they did not fit the mapping's datatype, summed over columns |
| Cells not in map | Cells skipped because the value was missing from a link's `map`, summed over columns |
| Properties fed by 2+ columns | Properties that receive values from two or more different columns (in `values`, or links with `column` + `map`) |
| Column/property range misfits | (column, property) pairs where the property's `rdfs:range` does not fit the column's cells: a datatype range that some cells are not valid for, a class as the range of a literal-valued property, a datatype as the range of a link, or mapped individuals not typed with the range class |

**C. LLM-traversable**

The combined graph is the base graph (`base/README.md`), the three ContaminOSO files, `extension.ttl` and `tdb_data.ttl`, loaded into one pyoxigraph store and treated as undirected, with literals as nodes. For each question a breadth-first search runs from the start nodes, up to 6 hops. An answer is reached at a literal equal to the expected value, or at a node whose `rdfs:label`/`skos:prefLabel` or IRI is the expected value. "reached" is the share of expected answers reached; "median hops" is over the answers reached.

| Question | Start | Expected answers (computed from `loader/tdb_pfas.csv`, the crosswalk and the base graph) |
|---|---|---|
| S1 | Town nodes with geoId prefix 23005 | Private wells (`featureType.PWSW`) in those towns with a PFOS (`DTXSID3031864`) result above 4.0 ng/L (µg/L, mg/L and pg/L are converted; results without a unit are skipped) |
| T1 | PFOS: its crosswalk IRIs and any node labelled `PFOS` | Processes with a non-empty `removal_raw` for `form_of_contaminant` = PFOS |
| T2 | PFOA: its crosswalk IRIs and any node labelled `PFOA` | The maximum `removal_value` for PFOA, Ion Exchange, Full, Percent Removal, and the `reference_number` of the row(s) that report it |
| T3 | Literals equal to, and nodes labelled, "Granular Activated Carbon" | The forms with Granular Activated Carbon rows at Full scale on Ground Water (a form is reached at its name or at one of its crosswalk IRIs) |
| B1 | The S1 wells | Processes with a Full-scale PFOS row where `removal_value` ≥ 90 (Percent Removal) |
| B2 | Each substance detected in Maine groundwater that has TDB rows, one search per substance | Any node made from a row with that substance's form, other than the substance itself. "reached" is the share of substances connected. |

S1 is a control: it uses only the base graph, so every builder must score the same.

In an undirected graph, class nodes are hubs: two nodes that share an `rdf:type` are 2 hops apart. The supplementary table repeats the search without `rdf:type` edges and without the triples of the ontology files, so that only instance data connects things.

| Column | Meaning |
|---|---|
| New terms with label / comment | Share of new classes and properties (object + datatype) with an `rdfs:label` / `rdfs:comment` in `extension.ttl` |
| TDB nodes with label | Share of the nodes in `row_nodes.json` that have an `rdfs:label` or `skos:prefLabel` anywhere in the combined graph |
| Join | Share of TDB rows whose compound has crosswalk IRIs and whose row nodes include one of those IRIs, linked by a triple to another node of the row (rather than a separate new node for the compound) |
