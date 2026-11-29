# Sol prompt: Qwen3.5 build runs, round 2 (twelve questions)

Paste everything below the line into Claude Code on a Sol compute node, started in the repository at `/scratch/sghos104/SER531Project/SER531Project_Team3`.

---

You are continuing the small-language-model side of a SER 531 (ASU) experiment on the Sol cluster. A previous session ran round 1: four Qwen3.5 models (2B, 4B, 9B, 27B), three seeds each, each building an ontology extension and mapping from a shared input package built around **six** competency questions. The team has now gone back to the full list of **twelve** questions. Your job is round 2: rerun all twelve builds with the twelve-question package, extend the shared base graph and the evaluation to cover the six added questions, and score everything. Deliverable 3 is due Sunday 6 December 2026, so results are needed by Thursday 3 December.

## Read first

- `PROGRESS.md`: everything round 1 did, including decisions D1 to D15, the environment, the problems and their fixes. Round 2 keeps every one of those decisions unless this prompt says otherwise.
- `prompts/sol_slm_builds.md`: the round 1 prompt. Its rules still apply.
- `build_pack/competency_questions.md`: the twelve questions and their definitions. `build_pack/competency_questions_round1.md` is the six-question file round 1 used.
- `build_pack/HUMAN_ARM_ROUND2.md`: what the human team is doing in parallel. Their merged ontology is now the project's reference, and its gold SPARQL queries will supply the ground truth later.
- `results/RESULTS.md` and `slm/evaluate.py`: how round 1 was scored.

## Rules

1. **You oversee. You do not build.** Never write, fix, complete or hint at ontology or mapping content for a model, and never edit a model's files. A model gets the input package and validator output pasted unchanged into the same feedback template as round 1.
2. **Same protocol as round 1, so the two rounds can be compared.** Same pinned model commits (`slm/models.json`), same vLLM version, same sampling values, context length and `max_tokens`, seeds 1, 2 and 3, the same three validation steps, at most five attempts, HermiT with unsupported datatypes ignored. OOPS! stays out of the feedback loop and is run once per build afterwards. The only thing that changes for the models is the content of `build_pack/`.
3. **Round 1 stays untouched.** Do not modify or delete anything under `builds/qwen3.5-*-s[123]/`, `results/metrics/`, `results/metrics_human-build-sairaj/`, `results/RESULTS.md` or `base/maine_base.nt.gz`. Round 2 writes to new paths (below). Do not delete or remove anything at all without asking.
4. **Leave the human side alone.** Do not write to `builds/human/` or to the branches `human-build`, `human-build-sairaj`, `human-build-v2`, `main` or `d3-round2`. Read `human-build-v2` only to evaluate it.
5. **Log everything**, as in round 1: every prompt, raw response with thinking, feedback, token counts, timings, job ids. Keep `PROGRESS.md` current under a new "Round 2" heading, so a fresh session can resume.
6. **Cluster rules.** No heavy work on a login node. Inference only inside sbatch jobs under account `grp_bshettah`.
7. **Stop and say so** if something cannot be done as specified. Do not quantize, swap a model, change the prompt template or change the number of attempts.
8. **Git.** Work on a new branch `slm-builds-r2`, created from `origin/d3-round2`. You may commit and push to `origin slm-builds-r2` without asking. Do not open a pull request and do not merge.

## Step 0: set up

1. Confirm you are on a compute node (`hostname` is not `sol-login*`).
2. `git fetch origin && git checkout -b slm-builds-r2 origin/d3-round2`. Check that `slm/`, `builds/`, `results/` and `base/` from round 1 are present. If round 1 files exist only on the local `slm-builds` checkout and not on this branch, stop and tell the user.
3. Reuse the round 1 environment (venv, `HF_HOME`, model weights, Java). Verify each still works with a short check before submitting jobs.

## Step 1: round 2 builds

- **Builder ids:** `qwen3.5-<size>-r2-s<seed>`, for example `qwen3.5-9b-r2-s1`. Each build lives in `builds/<builder>/`. The loader takes the builder id from the folder name, so the ontology IRI becomes `http://w3id.org/sawgraph-tdb/qwen3.5-9b-r2-s1`.
- **Prompt:** `slm/make_prompt.py` already reads `build_pack/competency_questions.md`, so it picks up the twelve questions. Change nothing else in the prompt. Record the new token count, and confirm it still leaves room for five attempts in the 131,072-token context.
- **Run:** the round 1 driver and job scripts, with the new builder ids. Submit 2B, 4B and 9B first, then 27B. All four sizes run, including 2B, even though no 2B build loaded in round 1.
- Write `run.json` and the attempt logs exactly as in round 1.

## Step 2: extend the base graph

Questions S3 and B3 use SAWGraph facility and stream data that round 1 left out, and B3 also needs the S2 cells of sample points. Build a second base file, `base/maine_base_r2.nt.gz`, that contains everything in `base/maine_base.nt.gz` plus the triples below, in SAWGraph's own vocabulary, pulled from the public endpoints (`https://apps.okn.us/<graph>/sparql`). Do not reconstruct triples from the CSVs in `sawgraph_dump/`; use those only to check counts. `sawgraph_pull.py` has the scoping patterns for each table.

| What | Graph | Triples | Check against `sawgraph_dump/` |
|---|---|---|---|
| Maine facilities | `fiokg` | `rdf:type` (keep `frs:FRS-Facility` and `frs:EPA-PFAS-Facility`), `rdfs:label`, `fio:ofIndustry`, `kwg:sfWithin` county, `kwg:sfWithin` S2 level-13 cell | 12,271 facilities, 365 flagged as EPA PFAS facilities |
| Industry codes | `fiokg` | `rdf:type`, `rdfs:label`, `dcterms:identifier`, `fio:subcodeOf` | 2,125 codes |
| Maine flow paths | `hydrologykg` | `rdf:type`, `hyf:downstreamFlowPath`, `kwg:sfCrosses` S2 cell | 32,243 flow paths, 101,349 flow path and cell pairs |
| Sample points | `sawgraph` | `kwg:sfWithin` S2 level-13 cell (round 1 kept only the town link) | the `s2_cell` column of `sample_points.csv` |
| Counties | `spatialkg` | `rdfs:label` for the Maine county nodes | the level 2 rows of `admin_regions.csv` |

Known QLever limits from round 1: a `CONSTRUCT` with `OPTIONAL` blocks runs out of memory, so use one simple triple pattern per query and split large pulls. Do not pull `hyf:downstreamFlowPathTC` (hundreds of millions of triples). Pull the direct `hyf:downstreamFlowPath` edges for Maine flow paths and compute the downstream closure locally when a question needs it.

Write `base/README_r2.md` with the queries, counts per predicate, the sha256 and the path. Keep the file out of git. The human team needs this file to write their gold queries for S3 and B3, so tell the user its path and size as soon as it exists.

## Step 3: extend the evaluation to twelve questions

Add the six questions to `slm/evaluate.py` without changing how the first six are computed. Every expected value comes from `loader/tdb_pfas.csv`, the crosswalk and the base graph, never from a build. Use the definitions in `build_pack/competency_questions.md` exactly.

| Question | Start nodes | Targets |
|---|---|---|
| S2 | Kennebec town nodes (geoId prefix 23011) | the distinct substances detected in groundwater samples there |
| S3 | the Kennebec County node | the EPA PFAS facilities in the county, and for each its industry |
| T4 | GenX: its crosswalk IRIs and any node labelled `GenX` | the processes whose reported GenX removal results are all at bench scale |
| B3 | facilities under NAICS 322 | each substance detected in surface water downstream that has TDB rows must be connected to those rows, as for B2 |
| B4 | the five substances detected most often at private wells | the removal values of their full-scale granular activated carbon rows |
| B5 | the private well or wells with the most distinct detected PFAS | the processes that have a full-scale row with at least 90% removal for every one of those PFAS that has TDB rows |

S2 and S3 use only the base graph, so like S1 they are controls and every build must score the same on them. Report both searches as in round 1, with and without `rdf:type` edges and ontology triples. A local check on the November CSV extract gave these values, which your base-graph computation should reproduce or explain: 30 distinct PFAS for S2, 21 facilities for S3 (17 with an industry), and PFOA, PFBA, PFPeA, PFHpA and PFHxA as the five substances for B4.

Then:

- Score all twelve round 2 builds on the twelve questions. Write `results/metrics_r2/<builder>.json`.
- Re-score the round 1 builds on the twelve questions as well, into `results/metrics_r2/` under their round 1 ids, with the round 2 base graph. This shows whether graphs built for six questions also serve the other six. Do not overwrite `results/metrics/`.
- When `origin/human-build-v2` contains `builds/human/extension.ttl` and `mapping.json`, evaluate it from a separate worktree, as round 1 did for the human build. If it is not there yet, give the exact command in the results file.
- Write `results/RESULTS_r2.md` in the format of `results/RESULTS.md`: the round 2 summary table (one row per model size, median and range over seeds), every individual run, the round 1 builds on twelve questions, notable failures with log paths, and a short "what changed from round 1" section. Report numbers and draw no conclusions about the research questions.

## Order of work and hand-off

1. Step 0, then submit the Step 1 jobs straight away, since they are the slow part.
2. While they run, do Step 2 and Step 3.
3. Commit and push `slm/`, `builds/qwen3.5-*-r2-*/` with logs, `base/README_r2.md`, `results/metrics_r2/`, `results/RESULTS_r2.md` and `PROGRESS.md` to `origin slm-builds-r2`.
4. Final message to the user: the round 2 loop outcomes per build, the summary table, what failed and why, where the round 2 base graph file is, and anything not done with what it would take.
