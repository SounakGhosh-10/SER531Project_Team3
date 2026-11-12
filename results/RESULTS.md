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

_Generated 2026-11-12 05:29 MST by `slm/make_results.py`. Model builds evaluated: 12 of 12. Human build evaluated: no._

> **The human build has not been evaluated yet.** Once `origin/human-build` contains `builds/human/`, run:
>
> ```
> cd /scratch/$USER/SER531Project/SER531Project_Team3
> git fetch origin human-build
> git worktree add /scratch/$USER/human-build origin/human-build
> sbatch slm/jobs/evaluate.sbatch human /scratch/$USER/human-build/builds/human
> # when that job has finished:
> /scratch/$USER/venvs/slm/bin/python slm/make_results.py
> ```

## Summary: one row per builder

Model rows give the median of the three seeds, with the range in brackets when the seeds differ. Yes/no metrics are counts of seeds. `[n=k]` means only k seeds had a value (the others did not load). The summary is one table, split by metric group to keep it readable.

### A. Valid

| Builder | Parses | Loader errors | Loads | Consistent (HermiT) | OOPS! critical | OOPS! important | OOPS! minor | Attempts used | Passed loop | New classes | New object props | New datatype props | New individuals | ContaminOSO terms reused |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated |
| qwen3.5-2b | 0/3 | 2 | 0/3 | n/a | n/a | n/a | n/a | 5 | 0/3 | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b | 3/3 | 0 (0–2) | 2/3 | 2/2 | 0 (0–1) | 2 (1–3) | 2 (1–2) | 5 (3–5) | 2/3 | 5 (4–6) | 7 (6–13) | 9 (7–10) | 28 (22–55) | 6 (3–8) |
| qwen3.5-9b | 3/3 | 0 | 3/3 | 3/3 | 0 | 0 (0–2) | 0 (0–4) | 2 (1–2) | 3/3 | 5 (4–15) | 7 (6–8) | 11 (10–12) | 23 (0–34) | 4 (1–6) |
| qwen3.5-27b | 3/3 | 0 | 3/3 | 3/3 | 0 | 1 (0–2) | 1 (0–3) | 2 (1–2) | 3/3 | 6 (6–7) | 5 (5–6) | 5 (4–7) | 7 (0–9) | 4 (3–6) |

### B. Accurate

| Builder | Recall overall | Compound | Process | Removal value | Scale | Water | Recall overall (outgoing edges only) | Columns unused | Cells failed datatype | Cells not in map | Properties fed by 2+ columns | Column/property range misfits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated |
| qwen3.5-2b | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b | 1 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 1.5 (0–3) [n=2] | 0 [n=2] | 2429.5 (0–4859) [n=2] | 0 [n=2] | 4 (1–7) [n=2] |
| qwen3.5-9b | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 1 (0–1) | 0 |
| qwen3.5-27b | 0.942 (0.933–0.992) | 0.96 (0.96–1) | 1 | 1 | 0.974 (0.974–1) | 0.74 (0.74–1) | 0.942 (0.933–0.992) | 2 (1–2) | 0 | 0 (0–1018) | 0 | 0 |

### C. LLM-traversable (all edges, as specified)

| Builder | S1 reached | S1 median hops | T1 reached | T1 median hops | T2 reached | T2 median hops | T3 reached | T3 median hops | B1 reached | B1 median hops | B2 reached | B2 median hops | New terms with label | New terms with comment | TDB nodes with label | Join |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated |
| qwen3.5-2b | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b | 1 [n=2] | 1 [n=2] | 1 [n=2] | 2 [n=2] | 1 [n=2] | 2 [n=2] | 1 [n=2] | 2 [n=2] | 1 [n=2] | 3.5 (3–4) [n=2] | 1 [n=2] | 2 (1–3) [n=2] | 1 [n=2] | 0.5 (0–1) [n=2] | 0.999 (0.998–1) [n=2] | 0.5 (0–1) [n=2] |
| qwen3.5-9b | 1 | 1 | 1 | 2 | 1 | 2 (2–2.5) | 1 | 2 | 1 | 4 (3–4) | 1 | 1 (1–2) | 1 | 0.853 (0.238–1) | 0.989 (0.983–1) | 1 (0–1) |
| qwen3.5-27b | 1 | 1 | 1 | 2 (2–3) | 1 (0.5–1) | 2.5 (2–3) | 0.733 (0.733–1) | 2 (2–3) | 1 | 4 | 1 | 1 | 1 | 0.438 (0–1) | 0.513 (0.021–1) | 1 |

### C, supplementary: paths without `rdf:type` edges and ontology triples

| Builder | S1 reached | S1 median hops | T1 reached | T1 median hops | T2 reached | T2 median hops | T3 reached | T3 median hops | B1 reached | B1 median hops | B2 reached | B2 median hops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated |
| qwen3.5-2b | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b | 1 [n=2] | 1 [n=2] | 0.5 (0–1) [n=2] | 2 [n=1] | 0.75 (0.5–1) [n=2] | 1.5 (1–2) [n=2] | 0.5 (0–1) [n=2] | 2 [n=1] | 0.5 (0–1) [n=2] | 4 [n=1] | 1 [n=2] | 2.5 (1–4) [n=2] |
| qwen3.5-9b | 1 | 1 | 1 | 2 | 1 | 2 (2–2.5) | 1 | 2 | 1 | 5 (4–5) | 1 | 1 (1–4) |
| qwen3.5-27b | 1 | 1 | 1 | 2 (2–3) | 1 (0.5–1) | 2.5 (2–3) | 0.733 (0.733–1) | 2 (2–3) | 1 | 4 (4–5) | 1 | 1 |

## Every individual run

### A. Valid

| Builder | Parses | Loader errors | Loads | Consistent (HermiT) | OOPS! critical | OOPS! important | OOPS! minor | Attempts used | Passed loop | New classes | New object props | New datatype props | New individuals | ContaminOSO terms reused |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated |
| qwen3.5-2b-s1 | no | 2 | no | n/a | n/a | n/a | n/a | 5 | no | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-s2 | no | 2 | no | n/a | n/a | n/a | n/a | 5 | no | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-s3 | no | 2 | no | n/a | n/a | n/a | n/a | 5 | no | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-s1 | yes | 0 | yes | yes | 1 | 2 | 1 | 3 | yes | 6 | 6 | 10 | 28 | 3 |
| qwen3.5-4b-s2 | yes | 2 | no | n/a | 0 | 3 | 2 | 5 | no | 4 | 13 | 9 | 22 | 8 |
| qwen3.5-4b-s3 | yes | 0 | yes | yes | 0 | 1 | 2 | 5 | yes | 5 | 7 | 7 | 55 | 6 |
| qwen3.5-9b-s1 | yes | 0 | yes | yes | 0 | 0 | 0 | 2 | yes | 4 | 7 | 12 | 0 | 1 |
| qwen3.5-9b-s2 | yes | 0 | yes | yes | 0 | 2 | 4 | 2 | yes | 15 | 8 | 11 | 23 | 6 |
| qwen3.5-9b-s3 | yes | 0 | yes | yes | 0 | 0 | 0 | 1 | yes | 5 | 6 | 10 | 34 | 4 |
| qwen3.5-27b-s1 | yes | 0 | yes | yes | 0 | 1 | 1 | 1 | yes | 6 | 5 | 5 | 0 | 6 |
| qwen3.5-27b-s2 | yes | 0 | yes | yes | 0 | 2 | 3 | 2 | yes | 7 | 5 | 4 | 7 | 3 |
| qwen3.5-27b-s3 | yes | 0 | yes | yes | 0 | 0 | 0 | 2 | yes | 6 | 6 | 7 | 9 | 4 |

### B. Accurate

| Builder | Recall overall | Compound | Process | Removal value | Scale | Water | Recall overall (outgoing edges only) | Columns unused | Cells failed datatype | Cells not in map | Properties fed by 2+ columns | Column/property range misfits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated |
| qwen3.5-2b-s1 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-s3 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-s1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 1 |
| qwen3.5-4b-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-s3 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 3 | 0 | 4859 | 0 | 7 |
| qwen3.5-9b-s1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| qwen3.5-9b-s2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 0 |
| qwen3.5-9b-s3 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 0 |
| qwen3.5-27b-s1 | 0.992 | 0.96 | 1 | 1 | 1 | 1 | 0.992 | 2 | 0 | 0 | 0 | 0 |
| qwen3.5-27b-s2 | 0.942 | 1 | 1 | 1 | 0.974 | 0.74 | 0.942 | 2 | 0 | 1018 | 0 | 0 |
| qwen3.5-27b-s3 | 0.933 | 0.96 | 1 | 1 | 0.974 | 0.74 | 0.933 | 1 | 0 | 0 | 0 | 0 |

### C. LLM-traversable (all edges, as specified)

| Builder | S1 reached | S1 median hops | T1 reached | T1 median hops | T2 reached | T2 median hops | T3 reached | T3 median hops | B1 reached | B1 median hops | B2 reached | B2 median hops | New terms with label | New terms with comment | TDB nodes with label | Join |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated |
| qwen3.5-2b-s1 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-s3 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-s1 | 1 | 1 | 1 | 2 | 1 | 2 | 1 | 2 | 1 | 4 | 1 | 1 | 1 | 1 | 1 | 1 |
| qwen3.5-4b-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-s3 | 1 | 1 | 1 | 2 | 1 | 2 | 1 | 2 | 1 | 3 | 1 | 3 | 1 | 0 | 0.998 | 0 |
| qwen3.5-9b-s1 | 1 | 1 | 1 | 2 | 1 | 2 | 1 | 2 | 1 | 4 | 1 | 1 | 1 | 1 | 0.983 | 1 |
| qwen3.5-9b-s2 | 1 | 1 | 1 | 2 | 1 | 2 | 1 | 2 | 1 | 3 | 1 | 2 | 1 | 0.853 | 1 | 0 |
| qwen3.5-9b-s3 | 1 | 1 | 1 | 2 | 1 | 2.5 | 1 | 2 | 1 | 4 | 1 | 1 | 1 | 0.238 | 0.989 | 1 |
| qwen3.5-27b-s1 | 1 | 1 | 1 | 2 | 1 | 2.5 | 0.733 | 2 | 1 | 4 | 1 | 1 | 1 | 0 | 0.021 | 1 |
| qwen3.5-27b-s2 | 1 | 1 | 1 | 2 | 0.5 | 2 | 1 | 2 | 1 | 4 | 1 | 1 | 1 | 0.438 | 1 | 1 |
| qwen3.5-27b-s3 | 1 | 1 | 1 | 3 | 1 | 3 | 0.733 | 3 | 1 | 4 | 1 | 1 | 1 | 1 | 0.513 | 1 |

### C, supplementary: paths without `rdf:type` edges and ontology triples

| Builder | S1 reached | S1 median hops | T1 reached | T1 median hops | T2 reached | T2 median hops | T3 reached | T3 median hops | B1 reached | B1 median hops | B2 reached | B2 median hops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated | not evaluated |
| qwen3.5-2b-s1 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-s3 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-s1 | 1 | 1 | 1 | 2 | 1 | 2 | 1 | 2 | 1 | 4 | 1 | 1 |
| qwen3.5-4b-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-s3 | 1 | 1 | 0 | n/a | 0.5 | 1 | 0 | n/a | 0 | n/a | 1 | 4 |
| qwen3.5-9b-s1 | 1 | 1 | 1 | 2 | 1 | 2 | 1 | 2 | 1 | 4 | 1 | 1 |
| qwen3.5-9b-s2 | 1 | 1 | 1 | 2 | 1 | 2 | 1 | 2 | 1 | 5 | 1 | 4 |
| qwen3.5-9b-s3 | 1 | 1 | 1 | 2 | 1 | 2.5 | 1 | 2 | 1 | 5 | 1 | 1 |
| qwen3.5-27b-s1 | 1 | 1 | 1 | 2 | 1 | 2.5 | 0.733 | 2 | 1 | 4 | 1 | 1 |
| qwen3.5-27b-s2 | 1 | 1 | 1 | 2 | 0.5 | 2 | 1 | 2 | 1 | 4 | 1 | 1 |
| qwen3.5-27b-s3 | 1 | 1 | 1 | 3 | 1 | 3 | 0.733 | 3 | 1 | 5 | 1 | 1 |

## Notable failures, by model

### Qwen3.5-2B

- `qwen3.5-2b-s1`: **failed_after_5** after 5 attempt(s); final files do not load (B and C not scored); the last attempt produced no `extension.ttl` and no `mapping.json`:
  - attempt 1 hit `max_tokens` while still thinking (32768 output tokens; answer 0 chars, thinking 60279 chars): `builds/qwen3.5-2b-s1/log/attempt_1_response.txt`, `attempt_1_thinking.txt`
  - attempt 1: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-s1/log/attempt_1_feedback.txt`)
  - attempt 2 hit `max_tokens` in the answer (32768 output tokens; answer 83819 chars, thinking 1540 chars): `builds/qwen3.5-2b-s1/log/attempt_2_response.txt`, `attempt_2_thinking.txt`
  - attempt 2: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-s1/log/attempt_2_feedback.txt`)
  - attempt 3 hit `max_tokens` in the answer (32768 output tokens; answer 83779 chars, thinking 1944 chars): `builds/qwen3.5-2b-s1/log/attempt_3_response.txt`, `attempt_3_thinking.txt`
  - attempt 3: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-s1/log/attempt_3_feedback.txt`)
  - attempt 4 hit `max_tokens` in the answer (32768 output tokens; answer 83814 chars, thinking 1755 chars): `builds/qwen3.5-2b-s1/log/attempt_4_response.txt`, `attempt_4_thinking.txt`
  - attempt 4: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-s1/log/attempt_4_feedback.txt`)
  - attempt 5 was cut off by the 131072-token context after 8795 output tokens (the prompt with history was 122277 tokens), so it did not get the full `max_tokens` of 32768: `builds/qwen3.5-2b-s1/log/attempt_5_thinking.txt`
  - attempt 5: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-s1/log/attempt_5_feedback.txt`)
- `qwen3.5-2b-s2`: **failed_after_5** after 5 attempt(s); final files do not load (B and C not scored):
  - attempt 1 hit `max_tokens` while still thinking (32768 output tokens; answer 0 chars, thinking 90431 chars): `builds/qwen3.5-2b-s2/log/attempt_1_response.txt`, `attempt_1_thinking.txt`
  - attempt 1: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-s2/log/attempt_1_feedback.txt`)
  - attempt 2: 8 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 40 of <>: Bad syntax (objectList expected) at ^ in: "...b'observation" .\n\n# TDBRow properties\n:tdbRow :hasTreatProcess'^b' ;\n    rdfs:label "treatm…" (`builds/qwen3.5-2b-s2/log/attempt_2_feedback.txt`)
  - attempt 3: 4 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 36 of <>: Bad syntax (objectList expected) at ^ in: "...b' substances" .\n\n# TDBRow properties\n:tdbRow :hasTreatProcess'^b' ;\n    rdfs:label "treatm…" (`builds/qwen3.5-2b-s2/log/attempt_3_feedback.txt`)
  - attempt 4: 4 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 40 of <>: Bad syntax (objectList expected) at ^ in: "...b'observation" .\n\n# TDBRow properties\n:tdbRow :hasTreatProcess'^b' ;\n    rdfs:label "treatm…" (`builds/qwen3.5-2b-s2/log/attempt_4_feedback.txt`)
  - attempt 5: 2 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 40 of <>: Bad syntax (objectList expected) at ^ in: "...b'observation" .\n\n# TDBRow properties\n:tdbRow :hasTreatProcess'^b' ;\n    rdfs:label "treatm…" (`builds/qwen3.5-2b-s2/log/attempt_5_feedback.txt`)
- `qwen3.5-2b-s3`: **failed_after_5** after 5 attempt(s); final files do not load (B and C not scored); the last attempt produced no `extension.ttl` and no `mapping.json`:
  - attempt 1 hit `max_tokens` while still thinking (32768 output tokens; answer 0 chars, thinking 116845 chars): `builds/qwen3.5-2b-s3/log/attempt_1_response.txt`, `attempt_1_thinking.txt`
  - attempt 1: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-s3/log/attempt_1_feedback.txt`)
  - attempt 2 hit `max_tokens` in the answer (32768 output tokens; answer 122179 chars, thinking 1092 chars): `builds/qwen3.5-2b-s3/log/attempt_2_response.txt`, `attempt_2_thinking.txt`
  - attempt 2: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-s3/log/attempt_2_feedback.txt`)
  - attempt 3 hit `max_tokens` in the answer (32768 output tokens; answer 102970 chars, thinking 1031 chars): `builds/qwen3.5-2b-s3/log/attempt_3_response.txt`, `attempt_3_thinking.txt`
  - attempt 3: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-s3/log/attempt_3_feedback.txt`)
  - attempt 4 hit `max_tokens` in the answer (32768 output tokens; answer 102983 chars, thinking 1074 chars): `builds/qwen3.5-2b-s3/log/attempt_4_response.txt`, `attempt_4_thinking.txt`
  - attempt 4: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-s3/log/attempt_4_feedback.txt`)
  - attempt 5 was cut off by the 131072-token context after 8383 output tokens (the prompt with history was 122689 tokens), so it did not get the full `max_tokens` of 32768: `builds/qwen3.5-2b-s3/log/attempt_5_thinking.txt`
  - attempt 5: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-s3/log/attempt_5_feedback.txt`)

### Qwen3.5-4B

- `qwen3.5-4b-s1`: **passed** after 3 attempt(s):
  - attempt 1 hit `max_tokens` in the answer (32768 output tokens; answer 65727 chars, thinking 15172 chars): `builds/qwen3.5-4b-s1/log/attempt_1_response.txt`, `attempt_1_thinking.txt`
  - attempt 1: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-4b-s1/log/attempt_1_feedback.txt`)
  - attempt 2: 5 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 13 of <>: Bad syntax (Prefix "rdf:" not bound) at ^ in: "...b'#############\n\n<http://w3id.org/sawgraph-tdb/qwen3.5-4b-s1> '^b'rdf:type owl:Ontology ;…" (`builds/qwen3.5-4b-s1/log/attempt_2_feedback.txt`)
- `qwen3.5-4b-s2`: **failed_after_5** after 5 attempt(s); final files do not load (B and C not scored):
  - attempt 1: 11 error(s), first: "ERROR mapping.json: node 'treatmentProcess' values[0]: property ext:processName is not declared as owl:DatatypeProperty in extension.ttl or the given ontologies" (`builds/qwen3.5-4b-s2/log/attempt_1_feedback.txt`)
  - attempt 2: 2 error(s), first: "ERROR mapping.json: node 'substance' values[0]: unknown key 'map' (allowed: column, property, datatype)" (`builds/qwen3.5-4b-s2/log/attempt_2_feedback.txt`)
  - attempt 3 hit `max_tokens` while still thinking (32768 output tokens; answer 0 chars, thinking 123864 chars): `builds/qwen3.5-4b-s2/log/attempt_3_response.txt`, `attempt_3_thinking.txt`
  - attempt 3: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-4b-s2/log/attempt_3_feedback.txt`)
  - attempt 4: 2 error(s), first: "ERROR mapping.json: node 'substance' values[0]: unknown key 'map' (allowed: column, property, datatype)" (`builds/qwen3.5-4b-s2/log/attempt_4_feedback.txt`)
  - attempt 5: 2 error(s), first: "ERROR mapping.json: node 'substance' values[0]: unknown key 'map' (allowed: column, property, datatype)" (`builds/qwen3.5-4b-s2/log/attempt_5_feedback.txt`)
- `qwen3.5-4b-s3`: **passed** after 5 attempt(s):
  - attempt 1: 5 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 29 of <>: Bad syntax (Prefix "ext:" not bound) at ^ in: "...b'##########################################################\n\n'^b'ext:TreatmentStudy a ow…" (`builds/qwen3.5-4b-s3/log/attempt_1_feedback.txt`)
  - attempt 2: 1 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 271 of <>: Bad syntax (expected '.' or '}' or ']' at end of statement) at ^ in: "...b'####\n\next:hasReferenceFromStudyRef a owl:propertyChainAxiom '^b…" (`builds/qwen3.5-4b-s3/log/attempt_2_feedback.txt`)
  - attempt 3: 30 error(s), first: "ERROR mapping.json: node 'treatmentStudy' values[0]: property ext:hasTreatmentProcess is not declared as owl:DatatypeProperty in extension.ttl or the given ontologies" (`builds/qwen3.5-4b-s3/log/attempt_3_feedback.txt`)
  - attempt 4: 1 error(s), first: "ERROR mapping.json: node 'treatmentStudy' values[0]: property ext:hasTreatmentProcess is not declared as owl:DatatypeProperty in extension.ttl or the given ontologies" (`builds/qwen3.5-4b-s3/log/attempt_4_feedback.txt`)

### Qwen3.5-9B

- `qwen3.5-9b-s1`: **passed** after 2 attempt(s):
  - attempt 1: 2 error(s), first: "ERROR mapping.json: node 'removal_result' values[2]: property ext:formOfContaminant is not declared as owl:DatatypeProperty in extension.ttl or the given ontologies" (`builds/qwen3.5-9b-s1/log/attempt_1_feedback.txt`)
- `qwen3.5-9b-s2`: **passed** after 2 attempt(s):
  - attempt 1: 4 error(s), first: "ERROR mapping.json: node 'treatability_study' values[1]: property ext:treatmentProcess is not declared as owl:DatatypeProperty in extension.ttl or the given ontologies" (`builds/qwen3.5-9b-s2/log/attempt_1_feedback.txt`)

### Qwen3.5-27B

- `qwen3.5-27b-s2`: **passed** after 2 attempt(s):
  - attempt 1: 1 error(s), first: "ERROR mapping.json: node 'row' values[2]: property ext:removalType is not declared as owl:DatatypeProperty in extension.ttl or the given ontologies" (`builds/qwen3.5-27b-s2/log/attempt_1_feedback.txt`)
- `qwen3.5-27b-s3`: **passed** after 2 attempt(s):
  - attempt 1 hit `max_tokens` while still thinking (32768 output tokens; answer 0 chars, thinking 102042 chars): `builds/qwen3.5-27b-s3/log/attempt_1_response.txt`, `attempt_1_thinking.txt`
  - attempt 1: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-27b-s3/log/attempt_1_feedback.txt`)

## Run facts

| Builder | Status | Attempts | Output tokens (all attempts) | Generation seconds | Errors per attempt | Finish reasons |
|---|---|---:|---:|---:|---|---|
| qwen3.5-2b-s1 | failed_after_5 | 5 | 139867 | 739 | 3, 3, 3, 3, 3 | length, length, length, length, length |
| qwen3.5-2b-s2 | failed_after_5 | 5 | 47783 | 245 | 3, 8, 4, 4, 2 | length, stop, stop, stop, stop |
| qwen3.5-2b-s3 | failed_after_5 | 5 | 139455 | 737 | 3, 3, 3, 3, 3 | length, length, length, length, length |
| qwen3.5-4b-s1 | passed | 3 | 44999 | 480 | 3, 5, 0 | length, stop, stop |
| qwen3.5-4b-s2 | failed_after_5 | 5 | 58414 | 588 | 11, 2, 3, 2, 2 | stop, stop, length, stop, stop |
| qwen3.5-4b-s3 | passed | 5 | 37753 | 410 | 5, 1, 30, 1, 0 | stop, stop, stop, stop, stop |
| qwen3.5-9b-s1 | passed | 2 | 7200 | 103 | 2, 0 | stop, stop |
| qwen3.5-9b-s2 | passed | 2 | 9262 | 128 | 4, 0 | stop, stop |
| qwen3.5-9b-s3 | passed | 1 | 6466 | 94 | 0 | stop |
| qwen3.5-27b-s1 | passed | 1 | 12013 | 493 | 0 | stop |
| qwen3.5-27b-s2 | passed | 2 | 12545 | 512 | 1, 0 | stop, stop |
| qwen3.5-27b-s3 | passed | 2 | 36883 | 1404 | 3, 0 | length, stop |
