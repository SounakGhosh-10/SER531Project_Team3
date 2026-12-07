# Project summary

*Human-Engineered versus LLM-Generated Ontologies as LLM Context over the Open Knowledge Network* (SER 531, ASU, Team 3). State on 5 December 2026, branch `slm-builds-r2`. Written by Claude (AI) from the result files named below. It gives numbers only and draws no conclusions about the research questions.

## Research direction

The human team and four Qwen3.5 models (2B, 4B, 9B, 27B) do the same task from the same build pack: extend the ContaminOSO ontology so that the 3,783 PFAS rows of EPA's Drinking Water Treatability Database (TDB) join SAWGraph's Maine data on the Open Knowledge Network. A build is an ontology (`extension.ttl`) and a mapping (`mapping.json`). A model gets up to five attempts, with the validator's errors fed back.

- **RQ1.** Does a human-engineered ontology and graph yield more correct answers than LLM-generated ones as context for the same answering model, and does this depend on model size?
- **RQ2.** Which LLM builds the best ontology and graph?
- **RQ3.** Where does human supervision change the outcome?

There are twelve competency questions (`build_pack/competency_questions.md`): S1 to S3 use SAWGraph only, T1 to T4 the TDB only, B1 to B5 both.

## What is there

| Path | Content |
|---|---|
| `sawgraph_dump/`, `tdb_dump/`, `ontologies/` | Source data and ontologies; checked against the live OKN in `KNOWLEDGE_GRAPHS.md` |
| `build_pack/`, `loader/` | The task, identical for every builder, and the shared loader and validator |
| `builds/<builder>/` | The 24 Qwen builds. The human build is on the `human-build-v2` branch. |
| `slm/` | Scripts and Slurm jobs for the builds, the evaluation and the comparison |
| `results/RESULTS.md`, `results/RESULTS_r2.md` | Build metrics of round 1 and round 2 |
| `results/gold_r2/` | Ground-truth answers of the twelve gold queries |
| `results/COMPARISON_r2.md` | Every build against the human build; the source of the table below, with the per-question tables |
| `results/KG_STATS_r2.md` | Statistics of the human graph |
| `results/sparql_r2/`, `results/answerer_r2/`, `results/vs_human_r2/` | Rewritten queries, answerer runs, scores |
| `submission/`, `docs/deliverable3_checklist.md` | Deliverable 3 files and the list of open items |
| `PROGRESS.md` | Log of every step, with job numbers |

## What has been done

1. **Data.** SAWGraph's Maine extract and the TDB were pulled and checked.
2. **Builds.** Round 1 (six questions) and round 2 (twelve questions), each with four model sizes and three seeds: 24 Qwen builds, of which 15 load.
3. **Ground truth.** The human build (`human-build-v2`, commit `39a55ce`) is the ground truth of round 2. Its twelve gold queries were run, and 12 of 12 answers agree with the answers the evaluator computes on its own.
4. **Comparison.** Every build that loads was compared with the human build in three ways:
   - **A. Alignment:** do the build's classes and properties correspond to the human ontology's 15 terms?
   - **B. Rewritten gold queries:** the human gold query with the build's terms swapped in by a script, run on the build's graph.
   - **C. LLM answerer:** a model that sees only the question, the build's ontology and three example rows writes its own query. Answerers: Gemma 4 31B and Qwen3.5-27B, three seeds each.

## Builds that passed the loop

| Model | Round 1 (six questions) | Round 2 (twelve questions) |
|---|---:|---:|
| Qwen3.5-2B | 0/3 | 0/3 |
| Qwen3.5-4B | 2/3 | 2/3 |
| Qwen3.5-9B | 3/3 | 2/3 |
| Qwen3.5-27B | 3/3 | 3/3 |

Never loaded, so there is no graph to compare: the six 2B builds, `4b-s2`, `4b-r2-s3` and `9b-r2-s2`.

## The human graph (ground truth)

- **Triples:** 10,586,467 in total: SAWGraph Maine data 10,544,900, ContaminOSO 674, the human extension 101, TDB rows 40,792.
- **Extension:** 4 classes, 4 object properties, 7 datatype properties and 4 individuals of its own, tied to Schema.org.
- **TDB part:** 3,783 removal results, 176 studies, 23 treatment processes, 99 substance nodes, of which 52 are SAWGraph substances.
- **Join:** 3,558 of the 3,783 rows are about a substance that has an observation in the Maine data.
- **Gold queries that needed care:** `S3.rq` does not parse in pyoxigraph, and `B5.rq` returns 48 rows under a different reading of the question. Corrected files are in `results/gold_r2/proposed/`. `B3.rq` is right but needs 4,793 seconds.

## Results

`27b-r2-s1` stands for `qwen3.5-27b-r2-s1` (round 2), `27b-s1` for `qwen3.5-27b-s1` (round 1). B covers T1 to T4 and B1 to B4. C covers eleven questions over three seeds. B5 has an empty answer and is reported apart.

| Build | A: recall | A: precision | A: F1 | B: exact (of 8) | B: mean F1 | C, Gemma: exact runs (of 33) | C, Gemma: mean F1 | C, Qwen: exact runs (of 33) | C, Qwen: mean F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human (reference and control) | 1 | 1 | 1 | 8 | 1 | 21 | 0.65 | 19 | 0.60 |
| 27b-r2-s1 | 1 | 0.84 | 0.91 | 8 | 1 | 22 | 0.70 | 20 | 0.61 |
| 27b-r2-s2 | 0.87 | 0.93 | 0.90 | 6 | 0.97 | 12 | 0.56 | 13 | 0.56 |
| 27b-r2-s3 | 0.87 | 0.88 | 0.87 | 6 | 0.97 | 11 | 0.51 | 13 | 0.56 |
| 9b-r2-s1 | 0.93 | 0.83 | 0.88 | 4 | 0.50 | 15 | 0.46 | 12 | 0.38 |
| 9b-r2-s3 | 1 | 0.68 | 0.81 | 0 | 0 | 8 | 0.24 | 9 | 0.27 |
| 4b-r2-s1 | 0.87 | 0.87 | 0.87 | 8 | 1 | 7 | 0.28 | 11 | 0.37 |
| 4b-r2-s2 | 1 | 0.85 | 0.92 | 4 | 0.50 | 17 | 0.52 | 12 | 0.38 |
| 27b-s1 | 0.93 | 0.88 | 0.90 | 4 | 0.72 | 11 | 0.56 | 15 | 0.65 |
| 27b-s2 | 0.93 | 0.88 | 0.90 | 4 | 0.62 | 12 | 0.50 | 16 | 0.57 |
| 27b-s3 | 0.93 | 0.84 | 0.89 | 5 | 0.84 | 13 | 0.57 | 11 | 0.50 |
| 9b-s1 | 0.93 | 0.74 | 0.82 | 8 | 1 | 16 | 0.50 | 18 | 0.55 |
| 9b-s2 | 0.93 | 0.56 | 0.70 | 4 | 0.50 | 15 | 0.46 | 11 | 0.35 |
| 9b-s3 | 0.93 | 0.76 | 0.84 | 7 | 0.88 | 20 | 0.62 | 23 | 0.72 |
| 4b-s1 | 0.87 | 0.79 | 0.83 | 8 | 1 | 17 | 0.56 | 21 | 0.64 |
| 4b-s3 | 0.80 | 0.74 | 0.77 | 0 | 0 | 4 | 0.14 | 6 | 0.19 |

**A.** None of the 15 builds ties a term to Schema.org, Wikidata or Data Commons.

**B.** One time limit of 900 seconds per query. A query that hit it was run once more and counts if the second run finished within 900 seconds.
- **Not expressible** (the build has no term the question needs; score 0): all eight questions on `9b-r2-s3` and `4b-s3`; B1 to B4 on `9b-r2-s1`, `4b-r2-s2` and `9b-s2`; T2 on `27b-s2`.
- **Hit the limit twice:** T4 and B2 on `27b-s1` and `27b-s2`; B2 on `27b-s3` and `9b-s3`.
- **Counted from the second run:** B3 on `27b-r2-s1` (223 seconds).
- **Less than exact:** T1 scores 0.93 on the five 27B builds other than `27b-r2-s1`; T3 scores 0.81 on four of them.
- **B5:** 8 builds return the empty answer, 2 hit the limit, 5 cannot express it.
- **S1 to S3:** the same query text for every build; run once, all exact.

**C.** 576 runs per answerer (16 graphs, 12 questions, 3 seeds), all made and scored.

| Answerer | Final query parses | Executed ok | Hit the limit twice | No query | Questions with 0 of 3 on the human graph |
|---|---:|---:|---:|---:|---|
| Gemma 4 31B | 490 | 461 | 29 | 86 | S3, B3, B4 |
| Qwen3.5-27B | 502 | 477 | 25 | 74 | B1, B3, B4 |

## Open

- The final report and the document with the user-interface screenshots are handed in with the deliverable and are not in the repo. The user interface itself, the graph browser, is in `app/` (added on 6 December 2026).
- The proposed `S3.rq`, `B3.rq` and `B5.rq` were checked on 6 December 2026 against the stored results, the public endpoint and the source tables (`results/gold_r2/checks_2026-12-06/`). A check by their owners in the human team is still open.
- This work is on `slm-builds-r2` only; nothing was merged into `main`.
