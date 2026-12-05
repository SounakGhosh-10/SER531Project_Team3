# Ground-truth answers for the twelve questions (round 2)

The human build on the `human-build-v2` branch (commit `39a55ce`) is the ground truth of round 2. This folder holds the answer of each of its twelve gold queries (`builds/human/queries/<ID>.rq`), run on the human combined graph.

- **Graph:** `base/maine_base_r2.nt.gz`, the three ContaminOSO files, and the human build's `extension.ttl` and `tdb_data.ttl` as the shared loader wrote them, loaded the way `slm/evaluate.py` loads them: 10,586,467 triples, the number `results/metrics_r2/human.json` reports. A query sees the union of the four parts.
- **Engine:** pyoxigraph 0.5.13 (`slm/run_queries.py`), one process per query. rdflib was not used.
- **Query files:** read from the worktree of `human-build-v2` and never changed. `<ID>.json` records the SHA-256 of the text that was run.
- **Files here:** `<ID>.csv` is the result set, `<ID>.json` the same with status, seconds and the kind and datatype of every term, `run.json` the summary of the first run. `proposed/` holds corrected or faster versions written by Claude (AI) for the owner of the query to check; each starts with a one-line reason.
- **Jobs:** 3194057 (all twelve, 15 minutes per query), 3194184 (B3, B4, B5 and B2 again, two hours per query), 3195406 (`proposed/B3.rq`; cancelled afterwards, while an earlier and slower form of `proposed/B5.rq` was running), 3195832 (`proposed/S3.rq` and `proposed/B5.rq`). An earlier form of `proposed/B5.rq` with two nested `NOT EXISTS` was cancelled after 58 minutes (3194389). Logs: `slm/jobs/logs/gold_r2_*.log`.
- **Regenerate this file:** `python slm/gold_compare.py --write`.

## Agreement with the evaluator

`slm/evaluate.py` computes an expected answer for every question on its own, from `loader/tdb_pfas.csv`, `build_pack/substance_crosswalk.csv` and the base graph, without the human ontology (the `expected` block of `results/metrics_r2/human.json`). The table compares the two. {{N_AGREE}} of the 12 ground-truth answers agree with the evaluator.

{{TABLE}}

## Which file is the ground truth

| Question | Ground truth | Why |
|---|---|---|
| S1, S2, T1, T2, T3, T4, B1, B2, B4 | the human team's file, unchanged | It ran and agrees with the evaluator. |
| B3 | the human team's `B3.rq`, unchanged (`B3.csv`) | It needs 4,793 seconds (80 minutes) in pyoxigraph, so the first run cut it at 15 minutes (`B3.json`); the second run with a two-hour limit finished (`B3_two_hour_limit.json`). `proposed/B3.rq` has the same conditions in subqueries, takes 178 seconds and returns a byte-identical result file. Method B rewrites the proposed form for each build, because the original form cannot run within the time limit. |
| S3 | `proposed/S3.rq` | `S3.rq` does not parse in pyoxigraph 0.5.13: the engine rejects any prefixed name with two dots in its local part, and `kwgr:administrativeRegion.USA.23011` is one. The query is valid SPARQL. The proposed file writes that one IRI in full and changes nothing else. |
| B5 | `proposed/B5.rq` | `B5.rq` reads the question as "for each PFAS of the well, list the processes", and returns one row per well and PFAS. The evaluator and the plan for this comparison read it as "which processes qualify for every PFAS of the well". The proposed file implements the second reading, keeps the well selection of `B5.rq` unchanged, and counts only the well's PFAS that have TDB rows. Its answer is empty, so B5 is reported separately everywhere. |

The owner of S3 and of B5 should check the proposed files. `B5.csv` in this folder is the output of the unchanged `B5.rq` and is kept for the record; it is not used for scoring.

## Notes on single questions

- **S3** returns 94 rows: 90 pairs of facility and industry code, and 4 facilities that have no industry code in the graph (the industry is optional in the query). The evaluator lists the same 21 facilities and the same 90 pairs.
- **T2** returns its one answer row twice (the PFOA substance has two nodes in SAWGraph, the acid and its anion, and the row links to both). The answer set has one row: 91 percent, reference number 2504.
- **T3** returns 26 substance nodes for 15 TDB compounds, for the same reason. The comparison is by TDB compound.
- **B4** returns each of the five substances twice, once per label of the substance (the TDB name and SAWGraph's name). The answer set has five rows.
- **B3**: `B3.rq` has a comment asking to check the IRI of NAICS code 322. Checked: the base graph uses `http://w3id.org/fio/v1/naics#NAICS-322`, which is what `naics:NAICS-322` in the query expands to.
- **B2 and T4** are slow in pyoxigraph (562 and 351 seconds) because the engine evaluates `FILTER NOT EXISTS` once per row. This matters for the time limit used when queries are run on the builds (900 seconds, `slm/exec_answers.py`).

## Running times

{{TIMING}}

## Answer keys

`slm/answer_keys.json` names, for each question, the answer columns and how an answer is compared by value. It was written on 5 December 2026 from the columns of the gold query files, before any build or answerer was scored, and is used unchanged for the rewritten gold queries (method B) and the LLM answerer (method C). `python slm/score_answers.py` prints the size of each ground-truth answer set.
