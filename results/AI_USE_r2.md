# Use of AI in round 2

This file records what was produced by AI systems in round 2 of the project, for the acknowledgments section of the report. It covers the two Claude Code working sessions of round 2: the session of 29 November 2026 (round 2 builds and their evaluation) and the session of 5 December 2026 (the human build as ground truth, methods A, B and C). Round 1 is recorded in the round 1 section of `PROGRESS.md`.

## AI systems and what each did

| System | Role | Output in the repo |
|---|---|---|
| Claude Code (Anthropic), model Claude Fable 5.2, running on ASU's Sol cluster | Wrote the experiment code, job scripts and report files listed below, ran the jobs, and wrote the commit messages. Every commit of round 2 on `slm-builds-r2` carries the line `Co-Authored-By: Claude Fable 5.2`. It followed two written prompts (`prompts/sol_slm_builds_round2.md`, `prompts/sol_round2_vs_human.md`). It did not write or correct any ontology or mapping of a build. | the files listed in the next two sections |
| Qwen3.5-2B, -4B, -9B, -27B (open-weight models, served with vLLM 0.33.0) | The models under test. Each wrote an ontology and a mapping from the same task prompt, three seeds per size. | `builds/qwen3.5-<size>-r2-s<seed>/extension.ttl`, `mapping.json`, and the full model output under `log/`. Nobody edited these files. |
| Gemma 4 31B (`google/gemma-4-31B-it`) and Qwen3.5-27B, as answerers | Wrote one SPARQL query per question, graph and seed (method C). | `results/answerer_r2/<answerer>/<graph>/<ID>_s<seed>.rq`, with the full output and thinking under `log/`. Nobody edited these files. |

## Not written by AI

- The human build of round 2 on the `human-build-v2` branch: `extension.ttl`, `mapping.json`, the twelve gold queries, `alignment.md` and `notes.md`, by the human team. Claude read them from a separate worktree and wrote nothing to that branch, to `main` or to `d3-round2`. (How the human team itself used AI is for the team to state.)
- The source data: EPA's Drinking Water Treatability Database and SAWGraph.
- The Deliverable 3 text in `docs/deliverable3_requirements.md` (the course's text, saved unchanged).
- The decisions: which questions, which models, that the human build is the ground truth, that the three unconfirmed OOPS! zeros of round 1 become `n/a`. The prompts state them; Claude carried them out.

## Files written by Claude in the session of 29 November 2026

| Files | What they are |
|---|---|
| `prompts/sol_slm_builds_round2.md` | the prompt for this session, saved as given |
| `build_pack/competency_questions.md` (changed), `build_pack/competency_questions_round1.md`, `build_pack/README.md` (two lines), `build_pack/HUMAN_ARM_ROUND2.md` | twelve questions for the builders; the round 1 list kept; the task sheet for the human team |
| `base/` (4 files: `maine_base_r2.nt.gz` and its notes) | the round 2 base graph, built from the SAWGraph pull |
| `slm/evaluate.py` (changed), `slm/common.py` (changed), `slm/make_results_r2.py`, `slm/oops_fill.py`, `slm/trace_path.py` | evaluation of twelve questions, results generator, OOPS! refill, path tracing |
| `slm/jobs/qwen3.5-{2b,4b,9b,27b}-r2.sbatch`, `slm/jobs/run_model_r2.sh`, `slm/jobs/evaluate_r2.sbatch`, `slm/jobs/trace_path.sbatch`, 35 job logs in `slm/jobs/logs/` | job scripts and their logs |
| `builds/qwen3.5-<size>-r2-s<seed>/` (12 folders) | written by the build driver: the model's files as it returned them, `run.json`, `load_report.json`, `tdb_data.ttl`, logs. The ontology and mapping in them are the Qwen models' work. |
| `results/metrics_r2/` (24 files), `results/RESULTS_r2.md`, `results/results_header_r2.md` | scores of the round 2 and round 1 builds on twelve questions |
| `PROGRESS.md`, `README.md`, `.gitignore` (changed) | log of the work, pointers |

## Files written by Claude in the session of 5 December 2026

| Files | What they are |
|---|---|
| `prompts/sol_round2_vs_human.md`, `docs/deliverable3_requirements.md` | the prompt for this session and the Deliverable 3 text, both saved as given |
| `results/RESULTS.md`, `prompts/paper_writing.md` (changed) | the three unconfirmed OOPS! zeros of round 1 changed to `n/a`, medians recomputed, one line of explanation each |
| `results/metrics_r2/human.json`, 18 other files in `results/metrics_r2/` (OOPS! fields), `slm/validate.py`, `slm/oops_fill.py` (changed) | the human build scored; OOPS! errors recorded as errors |
| `slm/run_queries.py`, `slm/gold_compare.py`, `slm/jobs/gold_r2.sbatch`, `gold_r2_long.sbatch`, `gold_r2_proposed.sbatch` | run the gold queries in pyoxigraph and compare with the evaluator |
| `results/gold_r2/` (result files, `README.md`), `results/gold_header_r2.md` | ground-truth answers |
| `results/gold_r2/proposed/S3.rq`, `B3.rq`, `B5.rq` | **queries written by Claude by hand**, proposed to the owners of the gold queries: S3 with one IRI written in full, B3 with the same conditions in subqueries, B5 for the reading "qualifies for every PFAS". Their result files are next to them. |
| `slm/answer_keys.json`, `slm/score_answers.py` | answer columns per question and the scorer |
| `slm/answerers.json`, `slm/answerer_config.json`, `slm/make_answer_prompt.py`, `slm/run_answerer.py`, `slm/jobs/run_answerer.sh`, `answerer-gemma-4-31b.sbatch`, `answerer-qwen3.5-27b.sbatch`, `download_answerer.sbatch`, `serve_check.sh`, `gemma-4-31b-check.sbatch` | method C: models, prompt, driver, jobs |
| `results/answerer_r2/` | written by the driver and the executor: the answerers' queries and outputs, execution results and scores |
| `slm/port_query.py`, `slm/exec_answers.py`, `slm/jobs/exec_answers.sbatch` | method B: query rewriting; running and scoring for B and C |
| `results/sparql_r2/<builder>/` (queries, `port.json`, result files), `results/sparql_r2/REVIEW.md` | rewritten gold queries and review notes |
| `slm/align.py`, `results/vs_human_r2/` | method A and the per-build numbers of A and B |
| `slm/make_comparison.py`, `results/comparison_header_r2.md`, `results/COMPARISON_r2.md` | the comparison report |
| `slm/make_results_r2.py`, `results/results_header_r2.md`, `results/RESULTS_r2.md` (changed) | the human build moved into "Reference build (ground truth)" |
| `slm/kg_stats.py`, `slm/jobs/kg_stats.sbatch`, `results/KG_STATS_r2.md`, `results/kg_stats_r2.json` | statistics of the human combined graph |
| `slm/make_submission_r2.py`, `submission/owl/human/human-build-v2.*`, `submission/owl/llm/qwen3.5-*-r2-s*.{ttl,owl}`, `submission/README.md` (section added) | round 2 ontologies copied and converted for the submission; the `.ttl` files are byte-for-byte copies of the builders' files |
| `results/AI_USE_r2.md`, `docs/deliverable3_checklist.md` | this file; the checklist |
| `PROGRESS.md` (changed), job logs in `slm/jobs/logs/` | log of the work |

## Queries: by script or by hand

| Queries | Count | How |
|---|---:|---|
| Gold queries `builds/human/queries/<ID>.rq` on `human-build-v2` | 12 | human team; run unchanged |
| `results/gold_r2/proposed/S3.rq`, `B3.rq`, `B5.rq` | 3 | Claude, by hand (see above); for the owners to check |
| Rewritten gold queries `results/sparql_r2/<builder>/<ID>.rq` (T1 to T4, B1 to B5; the human build and the 15 Qwen builds that load) | 110 | by script (`slm/port_query.py`), from the two `mapping.json` files |
| Rewritten gold queries written by hand | 0 | none; 34 build-and-question pairs are labelled "not expressible" and have no query |
| `results/sparql_r2/sawgraph_only/S1.rq`, `S2.rq`, `S3.rq` | 3 | copies (S1, S2 of the human team's files, S3 of the proposed file) |
| Answerer queries `results/answerer_r2/<answerer>/<graph>/<ID>_s<seed>.rq` | up to 1,152 | Gemma 4 31B and Qwen3.5-27B; not edited |
