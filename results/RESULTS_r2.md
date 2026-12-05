# Results, round 2: Qwen3.5 builds on twelve questions

Round 2 repeats the build experiment of round 1 (`results/RESULTS.md`) with the full list of twelve competency questions (`build_pack/competency_questions.md`). Every Qwen3.5 model got the same task, the same prompt template and the same feedback loop as in round 1. The only thing that changed for the models is the content of `build_pack/`: the question file, and two lines of its README that say "twelve" where they said "six". This file reports how each build scores on validity (A), accuracy (B) and LLM traversability (C), with C now covering twelve questions. It reports numbers only and draws no conclusions about the research questions. No answer is compared with a gold answer here. The human team's merged build and its twelve gold queries (`build_pack/HUMAN_ARM_ROUND2.md`) are on the `human-build-v2` branch; since 5 December 2026 that build is the ground truth of round 2 and no longer a contestant. Its metrics are in their own section, "Reference build (ground truth)", and it is not a row of the tables that compare the Qwen builds. The gold queries were run afterwards (`results/gold_r2/README.md`), and every Qwen build is compared with the human build in `results/COMPARISON_r2.md`.

- Round 2 builders: `qwen3.5-<size>-r2-s<seed>` for sizes 2b, 4b, 9b, 27b and seeds 1, 2, 3. They were built for twelve questions.
- Round 1 builders: `qwen3.5-<size>-s<seed>`. They were built for six questions and are scored here on all twelve, unchanged.
- `human`: the round 2 human build, read from the `human-build-v2` branch. It is the ground truth (section "Reference build (ground truth)").
- Per-builder numbers: `results/metrics_r2/<builder>.json`. The round 1 numbers stay in `results/metrics/`. Run logs: `builds/<builder>/log/` and `builds/<builder>/run.json`.
- How the runs were made, every decision and every problem: `PROGRESS.md`, under "Round 2".
- Regenerate this file: `python slm/make_results_r2.py`. Re-score one build: `sbatch slm/jobs/evaluate_r2.sbatch <builder>`.

## Settings shared by all model runs

The same as in round 1. The generator of this file compares each round 2 `run.json` with its round 1 counterpart and prints the outcome under "What changed from round 1".

| Setting | Value |
|---|---|
| Models | the four pinned commits in `slm/models.json` |
| Server | vLLM 0.33.0, `--language-model-only --reasoning-parser qwen3 --dtype bfloat16 --max-model-len 131072`, no quantization |
| GPU | one NVIDIA A100 80 GB per model (see each `run.json`) |
| Thinking | on (`chat_template_kwargs: {"enable_thinking": true}`) |
| Sampling | temperature 0.6, top_p 0.95, top_k 20 |
| `max_tokens` | 32768 |
| Seeds | 1, 2, 3 |
| Attempts | first answer plus up to 4 repairs; feedback is the validator's error lines, unchanged |
| Reasoner | HermiT bundled with owlready2 0.51, full TDB data, unsupported datatypes ignored |
| OOPS! | not in the feedback loop; run once per build during evaluation |

## What the columns mean

**A. Valid** and **B. Accurate** are defined in `results/RESULTS.md` and computed by the same code. In the OOPS! columns, `n/a` means that there is no `extension.ttl` that parses, or that the OOPS! service gave no answer, or that it answered with an error document instead of a scan. The notes under "What changed from round 1" say which builds are in which case. An OOPS! value of 0 in this file always comes from a scan that the service completed.

**C. LLM-traversable**

The combined graph is the round 2 base graph (`base/README_r2.md`), the three ContaminOSO files, `extension.ttl` and `tdb_data.ttl`, loaded into one pyoxigraph store and treated as undirected, with literals as nodes. For each question a breadth-first search runs from the start nodes, up to 6 hops. An answer is reached at a literal equal to the expected value, or at a node whose `rdfs:label`/`skos:prefLabel` or IRI is the expected value. "reached" is the share of expected answers reached; "median hops" is over the answers reached. The search measures distance in the graph. It does not check that a path follows the route a question describes.

The six questions of round 1 are searched exactly as in round 1. The six added questions follow `build_pack/competency_questions.md`:

| Question | Start | Expected answers (computed from `loader/tdb_pfas.csv`, the crosswalk and the base graph) |
|---|---|---|
| S1 | Town nodes with geoId prefix 23005 | Private wells (`featureType.PWSW`) in those towns with a PFOS (`DTXSID3031864`) result above 4.0 ng/L |
| S2 | Town nodes with geoId prefix 23011 | The distinct substances (`coso:ofDSSToxSubstance`) that have a numeric result in a groundwater sample (`sampleMaterialType.GW`) at a sample point in those towns |
| S3 | The county node `kwgr:administrativeRegion.USA.23011` | Each `frs:EPA-PFAS-Facility` that is `kwg:sfWithin` that county, and for each of them that has a `fio:ofIndustry` link, its industry (reached at any of the industry codes the facility links to) |
| T1 | PFOS: its crosswalk IRIs and any node labelled `PFOS` | Processes with a non-empty `removal_raw` for `form_of_contaminant` = PFOS |
| T2 | PFOA: its crosswalk IRIs and any node labelled `PFOA` | The maximum `removal_value` for PFOA, Ion Exchange, Full, Percent Removal, and the `reference_number` of the row(s) that report it |
| T3 | Literals equal to, and nodes labelled, "Granular Activated Carbon" | The forms with Granular Activated Carbon rows at Full scale on Ground Water |
| T4 | GenX: its crosswalk IRI and any node labelled `GenX` | Processes that have at least one GenX row with a non-empty `removal_raw`, all of them at `scale` "Bench" |
| B1 | The S1 wells | Processes with a Full-scale PFOS row where `removal_value` ≥ 90 (Percent Removal) |
| B2 | Each substance detected in Maine groundwater that has TDB rows, one search per substance | Any node made from a row with that substance's form, other than the substance itself. "reached" is the share of substances connected. |
| B3 | The facilities whose `fio:ofIndustry` is NAICS 322 or a code below it (`fio:subcodeOf`) | For each substance that has TDB rows and a numeric result in a surface-water sample (`sampleMaterialType.SW`) at a sample point downstream of one of those facilities: any node made from a row with that substance's form, other than the substance itself. "reached" is the share of those substances. |
| B3 from substance | Each of the B3 substances, one search per substance | The same targets as B3. This is the B2 search, run over B3's substances. |
| B4 | Each of the five substances with the most numeric results at private wells, one search per substance | Each distinct `removal_value` among that substance's rows with process Granular Activated Carbon, scale Full and removal type Percent Removal |
| B5 | Each private well with the largest number of distinct detected substances, one search per well | Processes that have, for every one of that well's substances with TDB rows, a Full-scale row with `removal_value` ≥ 90 (Percent Removal) |

"Downstream" in B3 follows the definition in the question file: the facility's S2 level-13 cell, the flow paths that cross it, every flow path reached from those by `hyf:downstreamFlowPath` any number of times, the cells those flow paths cross, and the sample points in those cells. The closure is computed locally from the direct edges.

Notes on the added questions:

- **S1, S2 and S3 are controls.** They use only the base graph, so every builder must score the same. The generator checks this and prints the outcome below.
- **B3 has two pairs of columns.** The prompt for this round gives the facilities as B3's start nodes and says each substance "must be connected to those rows, as for B2". "B3" is the search from the facilities. "B3 from substance" is the B2 search, run from each of B3's substances.
- **What the B3 search from the facilities finds.** B3's own route (facility, cell, flow path, cell, sample point, observation, substance, TDB row) is at least 7 hops, which is more than the 6-hop limit, so every B3 answer reached within 6 hops was reached another way. The paths were traced for two builds with `slm/trace_path.py` (`slm/jobs/logs/trace_path_2683431.log`). With all edges, the 3-hop paths run from a facility to one of its industry codes, to the class `owl:Thing`, to a crosswalk IRI of the substance, which counts as a row node because the build's rows link to it. Without `rdf:type` edges, the 3-hop paths run from a facility to an industry code, to that code's `dcterms:identifier` literal (for example "22"), to a TDB result whose `removal_raw` is the same literal; the 4-hop paths run from a facility to its S2 cell, to a sample point in the same cell, to an observation there, to a crosswalk IRI of the substance. None of the traced paths passes through a flow path. The metrics files also hold the B3 search with a 12-hop limit (`B3_12hops`); the generator prints below whether it differs.
- **B4.** A removal value is reached at any numeric literal equal to it, wherever that literal is in the graph. This is the rule round 1 used for T2.
- **B5 has no expected answer to reach.** See "Expected values of the added questions" below. Its columns read `n/a` for every builder.
- As in round 1, class nodes are hubs in an undirected graph, and the supplementary tables repeat the search without `rdf:type` edges and without the triples of the ontology files.

Label and join columns are as in round 1:

| Column | Meaning |
|---|---|
| New terms with label / comment | Share of new classes and properties (object + datatype) with an `rdfs:label` / `rdfs:comment` in `extension.ttl` |
| TDB nodes with label | Share of the nodes in `row_nodes.json` that have an `rdfs:label` or `skos:prefLabel` anywhere in the combined graph |
| Join | Share of TDB rows whose compound has crosswalk IRIs and whose row nodes include one of those IRIs, linked by a triple to another node of the row |

_Generated 2026-12-05 08:43 MST by `slm/make_results_r2.py`. Round 2 builds evaluated: 12 of 12. Round 1 builds evaluated on twelve questions: 12 of 12. Human build (`human-build-v2`) evaluated: yes._

## Reference build (ground truth)

The human build (`human-build-v2`) is the ground truth of round 2. It is not ranked with the Qwen builds, so it is not a row of the tables below. It was evaluated on 2026-12-05 04:15:35 MST from a separate worktree of `origin/human-build-v2` at commit 39a55ce (Jason Penilla, 04 Dec 2026 22:56); nothing was written into it. OOPS! answered with the error document for it as well, so its OOPS! columns read `n/a`. How every Qwen build compares with it is in `results/COMPARISON_r2.md`.

### Checks that it is fit to be the ground truth

| Check | Result |
|---|---|
| `extension.ttl` and `mapping.json` parse | yes |
| Shared loader | 0 errors, loads: yes; 6 warnings, 6 of them "new term outside your namespace" (the Schema.org terms and `skos:closeMatch`) |
| TDB triples loaded | 40,792; nodes per mapping node: result 3,783, process 3,783, substance 7,025, study 3,783 |
| HermiT, ontology and all TDB data | consistent, 0 unsatisfiable classes (41,563 triples in) |
| OOPS! | `n/a`: the service answered with its error document on every try |
| Recall on 200 sampled TDB rows | 1 overall (compound 199/199, process 200/200, removal value 163/163, scale 191/191, water 192/192); outgoing edges only: 1 |
| Columns unused | 1: `row_id` |
| Cells failed datatype / cells not in map | 0 / 0 |
| Properties fed by 2+ columns / range misfits | 0 / 0 |
| Join to SAWGraph substances | 3,558 of 3,558 rows whose compound has crosswalk IRIs are linked to them (1) |
| Searches in which every answer is reached | 13 of the 13 searches that have answers (all edges); 13 of the 13 searches that have answers (supplementary search). B3 is searched three ways (6 hops, 12 hops, from the substance). No answers to reach: B5 |
| Gold queries against the evaluator's expected answers | 12 of 12 agree (`results/gold_r2/README.md`; S3 and B5 through the files in `results/gold_r2/proposed/`) |
| Positive control of the query rewriting (human build to human build) | 9 of 9 gold answers reproduced exactly (`results/vs_human_r2/human.json`) |

### Its metrics, with the same columns as the tables below

**A. Valid**

| Builder | Parses | Loader errors | Loads | Consistent (HermiT) | OOPS! critical | OOPS! important | OOPS! minor | Attempts used | Passed loop | New classes | New object props | New datatype props | New individuals | ContaminOSO terms reused |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human (`human-build-v2`) | yes | 0 | yes | yes | n/a | n/a | n/a | n/a | n/a | 6 | 4 | 10 | 4 | 4 |

**B. Accurate**

| Builder | Recall overall | Compound | Process | Removal value | Scale | Water | Recall overall (outgoing edges only) | Columns unused | Cells failed datatype | Cells not in map | Properties fed by 2+ columns | Column/property range misfits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human (`human-build-v2`) | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |

**C. LLM-traversable, the six questions of round 1 (all edges, as specified)**

| Builder | S1 reached | S1 median hops | T1 reached | T1 median hops | T2 reached | T2 median hops | T3 reached | T3 median hops | B1 reached | B1 median hops | B2 reached | B2 median hops | New terms with label | New terms with comment | TDB nodes with label | Join |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human (`human-build-v2`) | 1 | 1 | 1 | 2 | 1 | 2.5 | 1 | 2 | 1 | 4 | 1 | 1 | 0.75 | 0.75 | 1 | 1 |

**C. LLM-traversable, the six added questions (all edges, as specified)**

| Builder | S2 reached | S2 median hops | S3 reached | S3 median hops | T4 reached | T4 median hops | B3 reached | B3 median hops | B3 from substance reached | B3 from substance median hops | B4 reached | B4 median hops | B5 reached | B5 median hops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human (`human-build-v2`) | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 3 | 1 | 1 | 1 | 2 | n/a | n/a |

**C, supplementary: the six questions of round 1 without `rdf:type` edges and ontology triples**

| Builder | S1 reached | S1 median hops | T1 reached | T1 median hops | T2 reached | T2 median hops | T3 reached | T3 median hops | B1 reached | B1 median hops | B2 reached | B2 median hops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human (`human-build-v2`) | 1 | 1 | 1 | 2 | 1 | 2.5 | 1 | 2 | 1 | 4 | 1 | 1 |

**C, supplementary: the six added questions without `rdf:type` edges and ontology triples**

| Builder | S2 reached | S2 median hops | S3 reached | S3 median hops | T4 reached | T4 median hops | B3 reached | B3 median hops | B3 from substance reached | B3 from substance median hops | B4 reached | B4 median hops | B5 reached | B5 median hops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human (`human-build-v2`) | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 4 | 1 | 1 | 1 | 2 | n/a | n/a |

## Loop outcomes

| Model | Round | Seed 1 | Seed 2 | Seed 3 | Passed |
|---|---|---|---|---|---:|
| Qwen3.5-2B | 2 (twelve questions) | failed after 5 | failed after 5 | failed after 5 | 0/3 |
| Qwen3.5-2B | 1 (six questions) | failed after 5 | failed after 5 | failed after 5 | 0/3 |
| Qwen3.5-4B | 2 (twelve questions) | passed, attempt 4 | passed, attempt 4 | failed after 5 | 2/3 |
| Qwen3.5-4B | 1 (six questions) | passed, attempt 3 | failed after 5 | passed, attempt 5 | 2/3 |
| Qwen3.5-9B | 2 (twelve questions) | passed, attempt 3 | failed after 5 | passed, attempt 2 | 2/3 |
| Qwen3.5-9B | 1 (six questions) | passed, attempt 2 | passed, attempt 2 | passed, attempt 1 | 3/3 |
| Qwen3.5-27B | 2 (twelve questions) | passed, attempt 2 | passed, attempt 2 | passed, attempt 1 | 3/3 |
| Qwen3.5-27B | 1 (six questions) | passed, attempt 1 | passed, attempt 2 | passed, attempt 2 | 3/3 |

## Round 2 summary: one row per model size

Rows give the median of the three seeds, with the range in brackets when the seeds differ. Yes/no metrics are counts of seeds. `[n=k]` means only k seeds had a value (the others did not load). The summary is one table, split by metric group to keep it readable.

### A. Valid

| Builder | Parses | Loader errors | Loads | Consistent (HermiT) | OOPS! critical | OOPS! important | OOPS! minor | Attempts used | Passed loop | New classes | New object props | New datatype props | New individuals | ContaminOSO terms reused |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b (round 2) | 0/3 | 2 (1–2) | 0/3 | n/a | n/a | n/a | n/a | 5 | 0/3 | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b (round 2) | 3/3 | 0 (0–2) | 2/3 | 2/2 | n/a | n/a | n/a | 4 (4–5) | 2/3 | 7 (3–7) | 6 (3–7) | 9 (7–9) | 61 (8–85) | 9 (9–10) |
| qwen3.5-9b (round 2) | 3/3 | 0 (0–32) | 2/3 | 2/2 | 0 | 2 | 2 (2–3) | 3 (2–5) | 2/3 | 6 (5–10) | 8 (5–9) | 12 (7–13) | 16 (0–33) | 3 (2–8) |
| qwen3.5-27b (round 2) | 3/3 | 0 | 3/3 | 3/3 | 0 [n=2] | 2.5 (2–3) [n=2] | 1 [n=2] | 2 (1–2) | 3/3 | 4 (4–7) | 4 (4–7) | 9 (6–11) | 0 (0–12) | 4 |

### B. Accurate

| Builder | Recall overall | Compound | Process | Removal value | Scale | Water | Recall overall (outgoing edges only) | Columns unused | Cells failed datatype | Cells not in map | Properties fed by 2+ columns | Column/property range misfits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b (round 2) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b (round 2) | 1 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 1 (0–2) [n=2] | 0 [n=2] | 297.5 (0–595) [n=2] | 0 [n=2] | 0.5 (0–1) [n=2] |
| qwen3.5-9b (round 2) | 1 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 0 [n=2] | 0 [n=2] | 0 [n=2] | 0 [n=2] | 0 [n=2] |
| qwen3.5-27b (round 2) | 0.992 (0.992–1) | 0.96 (0.96–1) | 1 | 1 | 1 | 1 | 0.992 (0.992–1) | 1 (0–2) | 0 | 0 | 0 | 0 |

### C. LLM-traversable, the six questions of round 1 (all edges, as specified)

| Builder | S1 reached | S1 median hops | T1 reached | T1 median hops | T2 reached | T2 median hops | T3 reached | T3 median hops | B1 reached | B1 median hops | B2 reached | B2 median hops | New terms with label | New terms with comment | TDB nodes with label | Join |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b (round 2) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b (round 2) | 1 [n=2] | 1 [n=2] | 1 [n=2] | 2 [n=2] | 1 [n=2] | 2.5 [n=2] | 1 [n=2] | 2 [n=2] | 1 [n=2] | 4 [n=2] | 1 [n=2] | 2 (1–3) [n=2] | 1 [n=2] | 0.5 (0–1) [n=2] | 0.968 (0.936–1) [n=2] | 0.5 (0–1) [n=2] |
| qwen3.5-9b (round 2) | 1 [n=2] | 1 [n=2] | 1 [n=2] | 3 (2–4) [n=2] | 1 [n=2] | 2.75 (2–3.5) [n=2] | 1 [n=2] | 3 (2–4) [n=2] | 1 [n=2] | 4 [n=2] | 1 [n=2] | 1.5 (1–2) [n=2] | 1 [n=2] | 0.63 (0.261–1) [n=2] | 1 [n=2] | 0 [n=2] |
| qwen3.5-27b (round 2) | 1 | 1 | 1 | 2 | 1 | 2.5 (2–3) | 0.733 (0.733–1) | 2 | 1 | 4 | 1 | 1 | 1 | 1 (0–1) | 0.988 (0.513–1) | 1 |

### C. LLM-traversable, the six added questions (all edges, as specified)

| Builder | S2 reached | S2 median hops | S3 reached | S3 median hops | T4 reached | T4 median hops | B3 reached | B3 median hops | B3 from substance reached | B3 from substance median hops | B4 reached | B4 median hops | B5 reached | B5 median hops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b (round 2) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b (round 2) | 1 [n=2] | 3 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 2 [n=2] | 1 [n=2] | 3.5 (3–4) [n=2] | 1 [n=2] | 1.75 (1–2.5) [n=2] | 1 [n=2] | 3 [n=2] | n/a | n/a |
| qwen3.5-9b (round 2) | 1 [n=2] | 3 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 3 (2–4) [n=2] | 1 [n=2] | 3.5 (3–4) [n=2] | 1 [n=2] | 1.5 (1–2) [n=2] | 1 [n=2] | 3 [n=2] | n/a | n/a |
| qwen3.5-27b (round 2) | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 3 | 1 | 1 | 1 | 2 (2–3) | n/a | n/a |

### C, supplementary: the six questions of round 1 without `rdf:type` edges and ontology triples

| Builder | S1 reached | S1 median hops | T1 reached | T1 median hops | T2 reached | T2 median hops | T3 reached | T3 median hops | B1 reached | B1 median hops | B2 reached | B2 median hops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b (round 2) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b (round 2) | 1 [n=2] | 1 [n=2] | 1 [n=2] | 2 [n=2] | 1 [n=2] | 2.5 [n=2] | 1 [n=2] | 2 [n=2] | 1 [n=2] | 4.5 (4–5) [n=2] | 1 [n=2] | 2.5 (1–4) [n=2] |
| qwen3.5-9b (round 2) | 1 [n=2] | 1 [n=2] | 0.5 (0–1) [n=2] | 2 [n=1] | 0.75 (0.5–1) [n=2] | 2.5 (2–3) [n=2] | 0.5 (0–1) [n=2] | 2 [n=1] | 0.5 (0–1) [n=2] | 5 [n=1] | 1 [n=2] | 2.5 (1–4) [n=2] |
| qwen3.5-27b (round 2) | 1 | 1 | 1 | 2 | 1 | 2.5 (2–3) | 0.733 (0.733–1) | 2 | 1 | 4 | 1 | 1 |

### C, supplementary: the six added questions without `rdf:type` edges and ontology triples

| Builder | S2 reached | S2 median hops | S3 reached | S3 median hops | T4 reached | T4 median hops | B3 reached | B3 median hops | B3 from substance reached | B3 from substance median hops | B4 reached | B4 median hops | B5 reached | B5 median hops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b (round 2) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b (round 2) | 1 [n=2] | 3 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 2 [n=2] | 1 [n=2] | 4.5 (4–5) [n=2] | 1 [n=2] | 2 (1–3) [n=2] | 1 [n=2] | 3 [n=2] | n/a | n/a |
| qwen3.5-9b (round 2) | 1 [n=2] | 3 [n=2] | 1 [n=2] | 1 [n=2] | 0.5 (0–1) [n=2] | 2 [n=1] | 1 [n=2] | 4.5 (4–5) [n=2] | 1 [n=2] | 2 (1–3) [n=2] | 0.87 (0.74–1) [n=2] | 3 [n=2] | n/a | n/a |
| qwen3.5-27b (round 2) | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 5 (4–5) | 1 | 1 | 1 | 2 (2–3) | n/a | n/a |

## Round 2: every individual run

### A. Valid

| Builder | Parses | Loader errors | Loads | Consistent (HermiT) | OOPS! critical | OOPS! important | OOPS! minor | Attempts used | Passed loop | New classes | New object props | New datatype props | New individuals | ContaminOSO terms reused |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b-r2-s1 | no | 2 | no | n/a | n/a | n/a | n/a | 5 | no | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-r2-s2 | no | 2 | no | n/a | n/a | n/a | n/a | 5 | no | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-r2-s3 | no | 1 | no | n/a | n/a | n/a | n/a | 5 | no | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-r2-s1 | yes | 0 | yes | yes | n/a | n/a | n/a | 4 | yes | 7 | 7 | 9 | 61 | 9 |
| qwen3.5-4b-r2-s2 | yes | 0 | yes | yes | n/a | n/a | n/a | 4 | yes | 7 | 6 | 7 | 8 | 9 |
| qwen3.5-4b-r2-s3 | yes | 2 | no | n/a | n/a | n/a | n/a | 5 | no | 3 | 3 | 9 | 85 | 10 |
| qwen3.5-9b-r2-s1 | yes | 0 | yes | yes | 0 | 2 | 2 | 3 | yes | 5 | 5 | 13 | 0 | 3 |
| qwen3.5-9b-r2-s2 | yes | 32 | no | n/a | 0 | 2 | 2 | 5 | no | 6 | 8 | 7 | 33 | 2 |
| qwen3.5-9b-r2-s3 | yes | 0 | yes | yes | 0 | 2 | 3 | 2 | yes | 10 | 9 | 12 | 16 | 8 |
| qwen3.5-27b-r2-s1 | yes | 0 | yes | yes | n/a | n/a | n/a | 2 | yes | 7 | 7 | 11 | 12 | 4 |
| qwen3.5-27b-r2-s2 | yes | 0 | yes | yes | 0 | 3 | 1 | 2 | yes | 4 | 4 | 6 | 0 | 4 |
| qwen3.5-27b-r2-s3 | yes | 0 | yes | yes | 0 | 2 | 1 | 1 | yes | 4 | 4 | 9 | 0 | 4 |

### B. Accurate

| Builder | Recall overall | Compound | Process | Removal value | Scale | Water | Recall overall (outgoing edges only) | Columns unused | Cells failed datatype | Cells not in map | Properties fed by 2+ columns | Column/property range misfits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b-r2-s1 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-r2-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-r2-s3 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-r2-s1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 2 | 0 | 595 | 0 | 1 |
| qwen3.5-4b-r2-s2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| qwen3.5-4b-r2-s3 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-9b-r2-s1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| qwen3.5-9b-r2-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-9b-r2-s3 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| qwen3.5-27b-r2-s1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| qwen3.5-27b-r2-s2 | 0.992 | 0.96 | 1 | 1 | 1 | 1 | 0.992 | 2 | 0 | 0 | 0 | 0 |
| qwen3.5-27b-r2-s3 | 0.992 | 0.96 | 1 | 1 | 1 | 1 | 0.992 | 1 | 0 | 0 | 0 | 0 |

### C. LLM-traversable, the six questions of round 1 (all edges, as specified)

| Builder | S1 reached | S1 median hops | T1 reached | T1 median hops | T2 reached | T2 median hops | T3 reached | T3 median hops | B1 reached | B1 median hops | B2 reached | B2 median hops | New terms with label | New terms with comment | TDB nodes with label | Join |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b-r2-s1 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-r2-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-r2-s3 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-r2-s1 | 1 | 1 | 1 | 2 | 1 | 2.5 | 1 | 2 | 1 | 4 | 1 | 1 | 1 | 1 | 0.936 | 1 |
| qwen3.5-4b-r2-s2 | 1 | 1 | 1 | 2 | 1 | 2.5 | 1 | 2 | 1 | 4 | 1 | 3 | 1 | 0 | 1 | 0 |
| qwen3.5-4b-r2-s3 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-9b-r2-s1 | 1 | 1 | 1 | 2 | 1 | 2 | 1 | 2 | 1 | 4 | 1 | 2 | 1 | 0.261 | 1 | 0 |
| qwen3.5-9b-r2-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-9b-r2-s3 | 1 | 1 | 1 | 4 | 1 | 3.5 | 1 | 4 | 1 | 4 | 1 | 1 | 1 | 1 | 1 | 0 |
| qwen3.5-27b-r2-s1 | 1 | 1 | 1 | 2 | 1 | 2.5 | 1 | 2 | 1 | 4 | 1 | 1 | 1 | 0 | 1 | 1 |
| qwen3.5-27b-r2-s2 | 1 | 1 | 1 | 2 | 1 | 2 | 0.733 | 2 | 1 | 4 | 1 | 1 | 1 | 1 | 0.988 | 1 |
| qwen3.5-27b-r2-s3 | 1 | 1 | 1 | 2 | 1 | 3 | 0.733 | 2 | 1 | 4 | 1 | 1 | 1 | 1 | 0.513 | 1 |

### C. LLM-traversable, the six added questions (all edges, as specified)

| Builder | S2 reached | S2 median hops | S3 reached | S3 median hops | T4 reached | T4 median hops | B3 reached | B3 median hops | B3 from substance reached | B3 from substance median hops | B4 reached | B4 median hops | B5 reached | B5 median hops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b-r2-s1 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-r2-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-r2-s3 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-r2-s1 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 3 | 1 | 1 | 1 | 3 | n/a | n/a |
| qwen3.5-4b-r2-s2 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 4 | 1 | 2.5 | 1 | 3 | n/a | n/a |
| qwen3.5-4b-r2-s3 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-9b-r2-s1 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 4 | 1 | 2 | 1 | 3 | n/a | n/a |
| qwen3.5-9b-r2-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-9b-r2-s3 | 1 | 3 | 1 | 1 | 1 | 4 | 1 | 3 | 1 | 1 | 1 | 3 | n/a | n/a |
| qwen3.5-27b-r2-s1 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 3 | 1 | 1 | 1 | 2 | n/a | n/a |
| qwen3.5-27b-r2-s2 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 3 | 1 | 1 | 1 | 2 | n/a | n/a |
| qwen3.5-27b-r2-s3 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 3 | 1 | 1 | 1 | 3 | n/a | n/a |

### C, supplementary: the six questions of round 1 without `rdf:type` edges and ontology triples

| Builder | S1 reached | S1 median hops | T1 reached | T1 median hops | T2 reached | T2 median hops | T3 reached | T3 median hops | B1 reached | B1 median hops | B2 reached | B2 median hops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b-r2-s1 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-r2-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-r2-s3 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-r2-s1 | 1 | 1 | 1 | 2 | 1 | 2.5 | 1 | 2 | 1 | 4 | 1 | 1 |
| qwen3.5-4b-r2-s2 | 1 | 1 | 1 | 2 | 1 | 2.5 | 1 | 2 | 1 | 5 | 1 | 4 |
| qwen3.5-4b-r2-s3 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-9b-r2-s1 | 1 | 1 | 1 | 2 | 1 | 2 | 1 | 2 | 1 | 5 | 1 | 4 |
| qwen3.5-9b-r2-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-9b-r2-s3 | 1 | 1 | 0 | n/a | 0.5 | 3 | 0 | n/a | 0 | n/a | 1 | 1 |
| qwen3.5-27b-r2-s1 | 1 | 1 | 1 | 2 | 1 | 2.5 | 1 | 2 | 1 | 4 | 1 | 1 |
| qwen3.5-27b-r2-s2 | 1 | 1 | 1 | 2 | 1 | 2 | 0.733 | 2 | 1 | 4 | 1 | 1 |
| qwen3.5-27b-r2-s3 | 1 | 1 | 1 | 2 | 1 | 3 | 0.733 | 2 | 1 | 4 | 1 | 1 |

### C, supplementary: the six added questions without `rdf:type` edges and ontology triples

| Builder | S2 reached | S2 median hops | S3 reached | S3 median hops | T4 reached | T4 median hops | B3 reached | B3 median hops | B3 from substance reached | B3 from substance median hops | B4 reached | B4 median hops | B5 reached | B5 median hops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b-r2-s1 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-r2-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-r2-s3 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-r2-s1 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 5 | 1 | 1 | 1 | 3 | n/a | n/a |
| qwen3.5-4b-r2-s2 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 4 | 1 | 3 | 1 | 3 | n/a | n/a |
| qwen3.5-4b-r2-s3 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-9b-r2-s1 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 4 | 1 | 3 | 1 | 3 | n/a | n/a |
| qwen3.5-9b-r2-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-9b-r2-s3 | 1 | 3 | 1 | 1 | 0 | n/a | 1 | 5 | 1 | 1 | 0.74 | 3 | n/a | n/a |
| qwen3.5-27b-r2-s1 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 4 | 1 | 1 | 1 | 2 | n/a | n/a |
| qwen3.5-27b-r2-s2 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 5 | 1 | 1 | 1 | 2 | n/a | n/a |
| qwen3.5-27b-r2-s3 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 5 | 1 | 1 | 1 | 3 | n/a | n/a |

## Round 1 builds on twelve questions

The twelve round 1 builds (`builds/qwen3.5-<size>-s<seed>/`, built for six questions) scored with the round 2 evaluation and the round 2 base graph. Nothing in the builds was changed. A and B do not depend on the questions, so only C is shown; the round 1 values of A and B are in `results/RESULTS.md`.

Check against `results/metrics/`: for 12 of the 12 round 1 builds evaluated here, every A column (other than OOPS!), every B column and every column of the six round 1 questions has the same value as in round 1.

### C. LLM-traversable, the six questions of round 1 (all edges, as specified)

| Builder | S1 reached | S1 median hops | T1 reached | T1 median hops | T2 reached | T2 median hops | T3 reached | T3 median hops | B1 reached | B1 median hops | B2 reached | B2 median hops | New terms with label | New terms with comment | TDB nodes with label | Join |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b (round 1 build) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b (round 1 build) | 1 [n=2] | 1 [n=2] | 1 [n=2] | 2 [n=2] | 1 [n=2] | 2 [n=2] | 1 [n=2] | 2 [n=2] | 1 [n=2] | 3.5 (3–4) [n=2] | 1 [n=2] | 2 (1–3) [n=2] | 1 [n=2] | 0.5 (0–1) [n=2] | 0.999 (0.998–1) [n=2] | 0.5 (0–1) [n=2] |
| qwen3.5-9b (round 1 build) | 1 | 1 | 1 | 2 | 1 | 2 (2–2.5) | 1 | 2 | 1 | 4 (3–4) | 1 | 1 (1–2) | 1 | 0.853 (0.238–1) | 0.989 (0.983–1) | 1 (0–1) |
| qwen3.5-27b (round 1 build) | 1 | 1 | 1 | 2 (2–3) | 1 (0.5–1) | 2.5 (2–3) | 0.733 (0.733–1) | 2 (2–3) | 1 | 4 | 1 | 1 | 1 | 0.438 (0–1) | 0.513 (0.021–1) | 1 |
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

### C. LLM-traversable, the six added questions (all edges, as specified)

| Builder | S2 reached | S2 median hops | S3 reached | S3 median hops | T4 reached | T4 median hops | B3 reached | B3 median hops | B3 from substance reached | B3 from substance median hops | B4 reached | B4 median hops | B5 reached | B5 median hops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b (round 1 build) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b (round 1 build) | 1 [n=2] | 3 [n=2] | 1 [n=2] | 1 [n=2] | 1 [n=2] | 2 [n=2] | 1 [n=2] | 3.5 (3–4) [n=2] | 1 [n=2] | 1.75 (1–2.5) [n=2] | 1 [n=2] | 2.5 (2–3) [n=2] | n/a | n/a |
| qwen3.5-9b (round 1 build) | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 3 (3–4) | 1 | 1 (1–2) | 1 | 3 (2–3) | n/a | n/a |
| qwen3.5-27b (round 1 build) | 1 | 3 | 1 | 1 | 1 | 2 (2–3) | 1 | 3 | 1 | 1 | 1 | 2 | n/a | n/a |
| qwen3.5-2b-s1 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-s3 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-s1 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 3 | 1 | 1 | 1 | 2 | n/a | n/a |
| qwen3.5-4b-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-s3 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 4 | 1 | 2.5 | 1 | 3 | n/a | n/a |
| qwen3.5-9b-s1 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 3 | 1 | 1 | 1 | 2 | n/a | n/a |
| qwen3.5-9b-s2 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 4 | 1 | 2 | 1 | 3 | n/a | n/a |
| qwen3.5-9b-s3 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 3 | 1 | 1 | 1 | 3 | n/a | n/a |
| qwen3.5-27b-s1 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 3 | 1 | 1 | 1 | 2 | n/a | n/a |
| qwen3.5-27b-s2 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 3 | 1 | 1 | 1 | 2 | n/a | n/a |
| qwen3.5-27b-s3 | 1 | 3 | 1 | 1 | 1 | 3 | 1 | 3 | 1 | 1 | 1 | 2 | n/a | n/a |

### C, supplementary: the six questions of round 1 without `rdf:type` edges and ontology triples

| Builder | S1 reached | S1 median hops | T1 reached | T1 median hops | T2 reached | T2 median hops | T3 reached | T3 median hops | B1 reached | B1 median hops | B2 reached | B2 median hops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b (round 1 build) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b (round 1 build) | 1 [n=2] | 1 [n=2] | 0.5 (0–1) [n=2] | 2 [n=1] | 0.75 (0.5–1) [n=2] | 1.5 (1–2) [n=2] | 0.5 (0–1) [n=2] | 2 [n=1] | 0.5 (0–1) [n=2] | 4 [n=1] | 1 [n=2] | 2.5 (1–4) [n=2] |
| qwen3.5-9b (round 1 build) | 1 | 1 | 1 | 2 | 1 | 2 (2–2.5) | 1 | 2 | 1 | 5 (4–5) | 1 | 1 (1–4) |
| qwen3.5-27b (round 1 build) | 1 | 1 | 1 | 2 (2–3) | 1 (0.5–1) | 2.5 (2–3) | 0.733 (0.733–1) | 2 (2–3) | 1 | 4 (4–5) | 1 | 1 |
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

### C, supplementary: the six added questions without `rdf:type` edges and ontology triples

| Builder | S2 reached | S2 median hops | S3 reached | S3 median hops | T4 reached | T4 median hops | B3 reached | B3 median hops | B3 from substance reached | B3 from substance median hops | B4 reached | B4 median hops | B5 reached | B5 median hops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-2b (round 1 build) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b (round 1 build) | 1 [n=2] | 3 [n=2] | 1 [n=2] | 1 [n=2] | 0.5 (0–1) [n=2] | 2 [n=1] | 1 [n=2] | 4.5 (4–5) [n=2] | 1 [n=2] | 2 (1–3) [n=2] | 1 [n=2] | 2.5 (2–3) [n=2] | n/a | n/a |
| qwen3.5-9b (round 1 build) | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 4 | 1 | 1 (1–3) | 1 | 3 (2–3) | n/a | n/a |
| qwen3.5-27b (round 1 build) | 1 | 3 | 1 | 1 | 1 | 2 (2–3) | 1 | 5 | 1 | 1 | 1 | 2 | n/a | n/a |
| qwen3.5-2b-s1 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-2b-s3 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-s1 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 4 | 1 | 1 | 1 | 2 | n/a | n/a |
| qwen3.5-4b-s2 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| qwen3.5-4b-s3 | 1 | 3 | 1 | 1 | 0 | n/a | 1 | 5 | 1 | 3 | 1 | 3 | n/a | n/a |
| qwen3.5-9b-s1 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 4 | 1 | 1 | 1 | 2 | n/a | n/a |
| qwen3.5-9b-s2 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 4 | 1 | 3 | 1 | 3 | n/a | n/a |
| qwen3.5-9b-s3 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 4 | 1 | 1 | 1 | 3 | n/a | n/a |
| qwen3.5-27b-s1 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 5 | 1 | 1 | 1 | 2 | n/a | n/a |
| qwen3.5-27b-s2 | 1 | 3 | 1 | 1 | 1 | 2 | 1 | 5 | 1 | 1 | 1 | 2 | n/a | n/a |
| qwen3.5-27b-s3 | 1 | 3 | 1 | 1 | 1 | 3 | 1 | 5 | 1 | 1 | 1 | 2 | n/a | n/a |

## Expected values of the added questions

These values are computed from the base graph, `loader/tdb_pfas.csv` and the crosswalk. They do not depend on a build: they are identical in 15 of the 15 metrics files of builds that load.

| Question | Expected value |
|---|---|
| S2 | 30 distinct substances, in 23 Kennebec town nodes (the same count, 30, when the sample point is taken from the sample's `coso:fromSamplePoint`) |
| S3 | 21 facilities, 17 of them with an industry (66 distinct industry codes) |
| T4 | Adsorptive Media, Ultraviolet Irradiation. Scales of the reported GenX results per process: Adsorptive Media: Bench; Granular Activated Carbon: Bench, Full, Pilot; Ion Exchange: Bench, Pilot; Membrane Separation: Pilot; Ultraviolet Irradiation: Bench |
| B3 | 47 facilities under NAICS 322 (45 with an S2 cell, 37 cells); 87 flow paths cross those cells, 732 with everything downstream; they cross 1072 cells holding 351 sample points, 19 of them with a surface-water detection; 25 substances detected, 24 with TDB rows. With no Full-scale TDB row (6): 8:2 FTSA (DTXSID00192353), Perfluorohexadecanoic acid (DTXSID1070800), Perfluorotridecanoate (DTXSID20892489), PFTeDA (DTXSID3059921), Perfluorononanesulfonate (DTXSID60873010), PFPeS (DTXSID8062600) |
| B4 | PFOA (DTXSID8031865): 9041 detected results, 42 rows, median 72; PFBA (DTXSID4059916): 8937 detected results, 11 rows, median 7.7; PFPeA (DTXSID6062599): 8208 detected results, 10 rows, median 48; PFHpA (DTXSID1037303): 8001 detected results, 11 rows, median 7; PFHxA (DTXSID3031862): 7993 detected results, 23 rows, median 36. No tie at rank 5. |
| B5 | Well EGAD sample point 142901 (d.egad.samplePoint.142901): 24 distinct detected substances, 23 with TDB rows. Processes that qualify for all of them: **none**. 11 of the 23 have no process with a Full-scale row at 90 % or more. Most substances covered by one process: Granular Activated Carbon (11), Membrane Separation (7), Ion Exchange (3) |
| B5 | Well EGAD sample point 143002 (d.egad.samplePoint.143002): 24 distinct detected substances, 23 with TDB rows. Processes that qualify for all of them: **none**. 11 of the 23 have no process with a Full-scale row at 90 % or more. Most substances covered by one process: Granular Activated Carbon (11), Membrane Separation (7), Ion Exchange (3) |

Controls. S1: the same in all 16 builds that load (17 answers, reached 1, median hops 1); S2: the same in all 16 builds that load (30 answers, reached 1, median hops 3); S3: the same in all 16 builds that load (38 answers, reached 1, median hops 1).

B3 with a 12-hop limit gives the same hop counts as B3 with the 6-hop limit in all 15 builds that load, in both searches.

## Notable failures in round 2, by model

### Qwen3.5-2B

- `qwen3.5-2b-r2-s1`: **failed_after_5** after 5 attempt(s); final files do not load (B and C not scored); the last attempt produced no `extension.ttl` and no `mapping.json`:
  - attempt 1 hit `max_tokens` while still thinking (32768 output tokens; answer 0 chars, thinking 118229 chars): `builds/qwen3.5-2b-r2-s1/log/attempt_1_response.txt`, `attempt_1_thinking.txt`
  - attempt 1: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-r2-s1/log/attempt_1_feedback.txt`)
  - attempt 2 hit `max_tokens` in the answer (32768 output tokens; answer 84395 chars, thinking 1282 chars): `builds/qwen3.5-2b-r2-s1/log/attempt_2_response.txt`, `attempt_2_thinking.txt`
  - attempt 2: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-r2-s1/log/attempt_2_feedback.txt`)
  - attempt 3 hit `max_tokens` in the answer (32768 output tokens; answer 84470 chars, thinking 1147 chars): `builds/qwen3.5-2b-r2-s1/log/attempt_3_response.txt`, `attempt_3_thinking.txt`
  - attempt 3: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-r2-s1/log/attempt_3_feedback.txt`)
  - attempt 4 hit `max_tokens` in the answer (32768 output tokens; answer 84477 chars, thinking 1186 chars): `builds/qwen3.5-2b-r2-s1/log/attempt_4_response.txt`, `attempt_4_thinking.txt`
  - attempt 4: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-r2-s1/log/attempt_4_feedback.txt`)
  - attempt 5 was cut off by the 131072-token context after 7276 output tokens (the prompt with history was 123796 tokens), so it did not get the full `max_tokens` of 32768: `builds/qwen3.5-2b-r2-s1/log/attempt_5_thinking.txt`
  - attempt 5: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-r2-s1/log/attempt_5_feedback.txt`)
- `qwen3.5-2b-r2-s2`: **failed_after_5** after 5 attempt(s); final files do not load (B and C not scored); the last attempt produced no `mapping.json`:
  - attempt 1 hit `max_tokens` in the answer (32768 output tokens; answer 95593 chars, thinking 1647 chars): `builds/qwen3.5-2b-r2-s2/log/attempt_1_response.txt`, `attempt_1_thinking.txt`
  - attempt 1: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-r2-s2/log/attempt_1_feedback.txt`)
  - attempt 2 hit `max_tokens` in the answer (32768 output tokens; answer 95690 chars, thinking 1469 chars): `builds/qwen3.5-2b-r2-s2/log/attempt_2_response.txt`, `attempt_2_thinking.txt`
  - attempt 2: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-r2-s2/log/attempt_2_feedback.txt`)
  - attempt 3 hit `max_tokens` in the answer (32768 output tokens; answer 95336 chars, thinking 2160 chars): `builds/qwen3.5-2b-r2-s2/log/attempt_3_response.txt`, `attempt_3_thinking.txt`
  - attempt 3: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-r2-s2/log/attempt_3_feedback.txt`)
  - attempt 4 was cut off by the 131072-token context after 7717 output tokens (the prompt with history was 123355 tokens), so it did not get the full `max_tokens` of 32768: `builds/qwen3.5-2b-r2-s2/log/attempt_4_thinking.txt`
  - attempt 4: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-r2-s2/log/attempt_4_feedback.txt`)
  - attempt 5 was cut off by the 131072-token context after 7647 output tokens (the prompt with history was 123425 tokens), so it did not get the full `max_tokens` of 32768: `builds/qwen3.5-2b-r2-s2/log/attempt_5_thinking.txt`
  - attempt 5: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-r2-s2/log/attempt_5_feedback.txt`)
- `qwen3.5-2b-r2-s3`: **failed_after_5** after 5 attempt(s); final files do not load (B and C not scored):
  - attempt 1 hit `max_tokens` while still thinking (32768 output tokens; answer 0 chars, thinking 146740 chars): `builds/qwen3.5-2b-r2-s3/log/attempt_1_response.txt`, `attempt_1_thinking.txt`
  - attempt 1: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-2b-r2-s3/log/attempt_1_feedback.txt`)
  - attempt 2: 8 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 127 of <>: Bad syntax (objectList expected) at ^ in: "...b'reatment process\n:tdb_treatment_process :hasTreatmentProcess'^b' .\n\n# TDB has TDB form of…" (`builds/qwen3.5-2b-r2-s3/log/attempt_2_feedback.txt`)
  - attempt 3: 1 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 117 of <>: Bad syntax (objectList expected) at ^ in: "...b'reatment process\n:tdb_treatment_process :hasTreatmentProcess'^b' .\n\n# TDB has TDB form of…" (`builds/qwen3.5-2b-r2-s3/log/attempt_3_feedback.txt`)
  - attempt 4: 1 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 117 of <>: Bad syntax (objectList expected) at ^ in: "...b'reatment process\n:tdb_treatment_process :hasTreatmentProcess'^b' .\n\n# TDB has TDB form of…" (`builds/qwen3.5-2b-r2-s3/log/attempt_4_feedback.txt`)
  - attempt 5: 1 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 117 of <>: Bad syntax (objectList expected) at ^ in: "...b'reatment process\n:tdb_treatment_process :hasTreatmentProcess'^b' .\n\n# TDB has TDB form of…" (`builds/qwen3.5-2b-r2-s3/log/attempt_5_feedback.txt`)

### Qwen3.5-4B

- `qwen3.5-4b-r2-s1`: **passed** after 4 attempt(s):
  - attempt 1: 68 error(s), first: "ERROR mapping.json: node 'treatment_result' values[0]: property ext:treatmentProcessName is not declared as owl:DatatypeProperty in extension.ttl or the given ontologies" (`builds/qwen3.5-4b-r2-s1/log/attempt_1_feedback.txt`)
  - attempt 2: 17 error(s), first: "ERROR mapping.json: node 'treatment_result' values[0]: property ext:treatmentProcessName is not declared as owl:DatatypeProperty in extension.ttl or the given ontologies" (`builds/qwen3.5-4b-r2-s1/log/attempt_2_feedback.txt`)
  - attempt 3: 17 error(s), first: "ERROR mapping.json: node 'treatment_result' values[0]: property ext:treatmentProcessName is not declared as owl:DatatypeProperty in extension.ttl or the given ontologies" (`builds/qwen3.5-4b-r2-s1/log/attempt_3_feedback.txt`)
- `qwen3.5-4b-r2-s2`: **passed** after 4 attempt(s):
  - attempt 1 hit `max_tokens` while still thinking (32768 output tokens; answer 0 chars, thinking 127954 chars): `builds/qwen3.5-4b-r2-s2/log/attempt_1_response.txt`, `attempt_1_thinking.txt`
  - attempt 1: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-4b-r2-s2/log/attempt_1_feedback.txt`)
  - attempt 2: 1 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 26 of <>: Bad syntax (Prefix "ext:" not bound) at ^ in: "...b'##########################################################\n\n'^b'ext:TDBTreatmentProcess…" (`builds/qwen3.5-4b-r2-s2/log/attempt_2_feedback.txt`)
  - attempt 3: 1 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 26 of <>: Bad syntax (Prefix "ext:" not bound) at ^ in: "...b'##########################################################\n\n'^b'ext:TDBTreatmentProcess…" (`builds/qwen3.5-4b-r2-s2/log/attempt_3_feedback.txt`)
- `qwen3.5-4b-r2-s3`: **failed_after_5** after 5 attempt(s); final files do not load (B and C not scored):
  - attempt 1: 1 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 9 of <>: Bad syntax (Prefix "rdf:" not bound) at ^ in: "...b'Schema#> .\n\n<http://w3id.org/sawgraph-tdb/qwen3.5-4b-r2-s3> '^b'rdf:type owl:Ontology ;\…" (`builds/qwen3.5-4b-r2-s3/log/attempt_1_feedback.txt`)
  - attempt 2: 1 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 9 of <>: Bad syntax (Prefix "rdf:" not bound) at ^ in: "...b'Schema#> .\n\n<http://w3id.org/sawgraph-tdb/qwen3.5-4b-r2-s3> '^b'rdf:type owl:Ontology ;\…" (`builds/qwen3.5-4b-r2-s3/log/attempt_2_feedback.txt`)
  - attempt 3: 1 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 258 of <>: Bad syntax (expected item in list or ')') at ^ in: "...b'    coso:ofDSSToxSubstance dsstox:DTXSID50469320 .\n\n:PFHxS ('^b'branched) a coso:…" (`builds/qwen3.5-4b-r2-s3/log/attempt_3_feedback.txt`)
  - attempt 4: 6 error(s), first: "ERROR mapping.json: node 'result' values[1]: property ext:hasQualifier is not declared as owl:DatatypeProperty in extension.ttl or the given ontologies" (`builds/qwen3.5-4b-r2-s3/log/attempt_4_feedback.txt`)
  - attempt 5: 2 error(s), first: "ERROR mapping.json: node 'scale': class ext:ScaleBench is not declared as owl:Class in extension.ttl or the given ontologies" (`builds/qwen3.5-4b-r2-s3/log/attempt_5_feedback.txt`)

### Qwen3.5-9B

- `qwen3.5-9b-r2-s1`: **passed** after 3 attempt(s):
  - attempt 1: 1 error(s), first: "ERROR mapping.json: JSON parse error: Expecting ',' delimiter: line 73 column 7 (char 5565)" (`builds/qwen3.5-9b-r2-s1/log/attempt_1_feedback.txt`)
  - attempt 2: 4 error(s), first: "ERROR mapping.json: node 'contaminant' values[1]: unknown column 'cas'" (`builds/qwen3.5-9b-r2-s1/log/attempt_2_feedback.txt`)
- `qwen3.5-9b-r2-s2`: **failed_after_5** after 5 attempt(s); final files do not load (B and C not scored):
  - attempt 1: 5 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 199 of <>: Bad syntax (Prefix "rdf:" not bound) at ^ in: "...b'nce" ;\n    rdfs:domain ext:RemovalResult ;\n    rdfs:range [ '^b'rdf:type owl:Class ; o…" (`builds/qwen3.5-9b-r2-s2/log/attempt_1_feedback.txt`)
  - attempt 2: 1 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 88 of <>: Bad syntax (Prefix "rdf:" not bound) at ^ in: "...b'nce" ;\n    rdfs:domain ext:RemovalResult ;\n    rdfs:range [ '^b'rdf:type owl:Class ; ow…" (`builds/qwen3.5-9b-r2-s2/log/attempt_2_feedback.txt`)
  - attempt 3: 32 error(s), first: "ERROR mapping.json: node 'contaminant_form' links[0]: map['PFOS'] -> dsstox:DTXSID3031864 is not declared in extension.ttl or the given ontologies" (`builds/qwen3.5-9b-r2-s2/log/attempt_3_feedback.txt`)
  - attempt 4: 32 error(s), first: "ERROR mapping.json: node 'contaminant_form' links[0]: map['PFOS'] -> dsstox:DTXSID3031864 is not declared in extension.ttl or the given ontologies" (`builds/qwen3.5-9b-r2-s2/log/attempt_4_feedback.txt`)
  - attempt 5: 32 error(s), first: "ERROR mapping.json: node 'contaminant_form' links[0]: map['PFOS'] -> dsstox:DTXSID3031864 is not declared in extension.ttl or the given ontologies" (`builds/qwen3.5-9b-r2-s2/log/attempt_5_feedback.txt`)
- `qwen3.5-9b-r2-s3`: **passed** after 2 attempt(s):
  - attempt 1: 3 error(s), first: "ERROR mapping.json: node 'result' links[2]: give either "node" or "column" + "map", not both" (`builds/qwen3.5-9b-r2-s3/log/attempt_1_feedback.txt`)

### Qwen3.5-27B

- `qwen3.5-27b-r2-s1`: **passed** after 2 attempt(s):
  - attempt 1: 1 error(s), first: "ERROR extension.ttl: Turtle parse error: at line 197 of <>: Bad syntax (expected '.' or '}' or ']' at end of statement) at ^ in: "...b'chScale rdf:type :StudyScale ;\n    rdfs:label "Bench" ;\n    '^b…" (`builds/qwen3.5-27b-r2-s1/log/attempt_1_feedback.txt`)
- `qwen3.5-27b-r2-s2`: **passed** after 2 attempt(s):
  - attempt 1 hit `max_tokens` while still thinking (32768 output tokens; answer 0 chars, thinking 93904 chars): `builds/qwen3.5-27b-r2-s2/log/attempt_1_response.txt`, `attempt_1_thinking.txt`
  - attempt 1: 3 error(s), first: "Your answer must contain a turtle block and a json block." (`builds/qwen3.5-27b-r2-s2/log/attempt_1_feedback.txt`)

## Run facts, round 2

| Builder | Status | Attempts | Output tokens (all attempts) | Generation seconds | Errors per attempt | Finish reasons |
|---|---|---:|---:|---:|---|---|
| qwen3.5-2b-r2-s1 | failed_after_5 | 5 | 138348 | 731 | 3, 3, 3, 3, 3 | length, length, length, length, length |
| qwen3.5-2b-r2-s2 | failed_after_5 | 5 | 113668 | 606 | 3, 3, 3, 3, 3 | length, length, length, length, length |
| qwen3.5-2b-r2-s3 | failed_after_5 | 5 | 50061 | 261 | 3, 8, 1, 1, 1 | length, stop, stop, stop, stop |
| qwen3.5-4b-r2-s1 | passed | 4 | 52887 | 585 | 68, 17, 17, 0 | stop, stop, stop, stop |
| qwen3.5-4b-r2-s2 | passed | 4 | 45809 | 510 | 3, 1, 1, 0 | length, stop, stop, stop |
| qwen3.5-4b-r2-s3 | failed_after_5 | 5 | 60061 | 647 | 1, 1, 1, 6, 2 | stop, stop, stop, stop, stop |
| qwen3.5-9b-r2-s1 | passed | 3 | 19284 | 268 | 1, 4, 0 | stop, stop, stop |
| qwen3.5-9b-r2-s2 | failed_after_5 | 5 | 27858 | 376 | 5, 1, 32, 32, 32 | stop, stop, stop, stop, stop |
| qwen3.5-9b-r2-s3 | passed | 2 | 11561 | 167 | 3, 0 | stop, stop |
| qwen3.5-27b-r2-s1 | passed | 2 | 10382 | 427 | 1, 0 | stop, stop |
| qwen3.5-27b-r2-s2 | passed | 2 | 42472 | 1604 | 3, 0 | length, stop |
| qwen3.5-27b-r2-s3 | passed | 1 | 8896 | 372 | 0 | stop |

## What changed from round 1

- **Build package.** `build_pack/competency_questions.md` lists twelve questions (S2, S3, T4, B3, B4 and B5 are added, with their definitions); `build_pack/README.md` says "twelve" in two places. The other task files, the system message, the closing instruction and the feedback template are the same. The prompt is 26,059 tokens (round 1: 24,957).
- **Builder ids.** `qwen3.5-<size>-r2-s<seed>`, so the ontology IRI of a round 2 build is `http://w3id.org/sawgraph-tdb/qwen3.5-<size>-r2-s<seed>`.
- Run settings recorded in `run.json` (model commit, vLLM version, dtype, quantization, thinking, sampling, `max_tokens`, context length, attempts, validation settings, tensor parallel, GPU model): identical to the round 1 run of the same model and seed for 12 of 12 round 2 runs.
- **Attempts that did not get the full `max_tokens`.** When earlier answers of a run are each 32,768 tokens long, the history fills the 131,072-token context and vLLM stops the next attempt early. The settings were left as they are (as in round 1). Round 2: 3 attempt(s): `qwen3.5-2b-r2-s1` attempt 5 (7,276 output tokens after a 123,796-token prompt); `qwen3.5-2b-r2-s2` attempt 4 (7,717 output tokens after a 123,355-token prompt); `qwen3.5-2b-r2-s2` attempt 5 (7,647 output tokens after a 123,425-token prompt). Round 1: 2 attempt(s): `qwen3.5-2b-s1` attempt 5 (8,795 output tokens after a 122,277-token prompt); `qwen3.5-2b-s3` attempt 5 (8,383 output tokens after a 122,689-token prompt). Every other attempt of every run had the full 32,768.
- **Base graph.** `base/maine_base_r2.nt.gz` holds every triple of the round 1 file plus 481,321 triples for Maine facilities, industry codes, flow paths, the S2 cells of sample points and county labels (`base/README_r2.md`). All twelve questions are searched on it, for round 2 and round 1 builds alike.
- **Evaluation.** Six questions were added to `slm/evaluate.py` (`--round 2`). The six round 1 questions are computed by the same code. Results go to `results/metrics_r2/`; `results/metrics/` and `results/RESULTS.md` are as round 1 left them.
- OOPS!, round 2 builds: 5 of the 9 builds with an `extension.ttl` that parses were scanned; for 4 the service answered with an error document ("OOPS! something went wrong. There was an unexpected error.") instead of a scan, on every try, so their OOPS! columns read `n/a`: `qwen3.5-27b-r2-s1`, `qwen3.5-4b-r2-s1`, `qwen3.5-4b-r2-s2`, `qwen3.5-4b-r2-s3`. 9 of these results were obtained after the evaluation, on 5 Dec 2026, by `slm/oops_fill.py`, because the service was down (HTTP 503) on 29 Nov.
- OOPS!, round 1 builds re-scored here: 6 of the 9 builds with an `extension.ttl` that parses were scanned; for 3 the service answered with an error document ("OOPS! something went wrong. There was an unexpected error.") instead of a scan, on every try, so their OOPS! columns read `n/a`: `qwen3.5-27b-s3`, `qwen3.5-9b-s1`, `qwen3.5-9b-s3`. 9 of these results were obtained after the evaluation, on 5 Dec 2026, by `slm/oops_fill.py`, because the service was down (HTTP 503) on 29 Nov. For 6 round 1 builds the counts are the same as in `results/RESULTS.md`. **`qwen3.5-9b-s1`, `qwen3.5-9b-s3`, `qwen3.5-27b-s3` read 0 / 0 / 0 in `results/RESULTS.md` until 5 December 2026.** The round 1 code counted any answer without pitfalls as "no pitfalls", and an error document has none. What the service answered on 12 Nov was not kept, so those round 1 zeros cannot be confirmed; on 5 Dec the service returns the error document for all of them. On 5 December the three rows were changed to `n/a` in `results/RESULTS.md` and in the table of `prompts/paper_writing.md`, and the 9B and 27B medians were recomputed without them (decision of the project owner). `results/metrics/` was left as it is, so `slm/make_results.py` would write the zeros again and must not be run for `results/RESULTS.md`.
- **Human build.** Round 1 had two separate human builds (`human-build`, `human-build-sairaj`). Round 2 has one merged build on `human-build-v2`, which is the ground truth. It was evaluated on 2026-12-05 04:15:35 MST from a separate worktree of `origin/human-build-v2` at commit 39a55ce (Jason Penilla, 04 Dec 2026 22:56); nothing was written into it. Its metrics are in the section "Reference build (ground truth)". OOPS! answered with the error document for it as well, so its OOPS! columns read `n/a`.

