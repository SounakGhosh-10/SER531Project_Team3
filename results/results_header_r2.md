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
