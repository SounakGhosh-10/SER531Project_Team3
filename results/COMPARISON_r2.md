# Every Qwen build against the human build (round 2)

In round 2 the human build (`human-build-v2`, commit `39a55ce`) is the ground truth and no longer a contestant. Every Qwen3.5 build that loads, from round 2 (built for twelve questions) and from round 1 (built for six), is compared with it in three ways:

- **A. Alignment.** Do the classes and properties of the build correspond to those of the human ontology?
- **B. Rewritten gold queries.** The human team's gold query for a question, with the human terms swapped for the build's terms by a script: does it return the human build's answer on the build's graph?
- **C. LLM answerer.** A language model that sees only the question, the build's ontology and three example rows writes its own query: does it return the human build's answer?

This file reports numbers only and draws no conclusions about the research questions. It gives counts and scores; no significance test was run.

- **Ground truth.** The answers of the human team's twelve gold queries on the human combined graph, in pyoxigraph (`results/gold_r2/`, with the comparison against the evaluator's own expected answers in `results/gold_r2/README.md`: 12 of 12 agree). Three of the twelve needed care: `S3.rq` does not parse in pyoxigraph and `B5.rq` answers a different reading of the question, so their ground truth comes from the corrected files in `results/gold_r2/proposed/`; `B3.rq` is used unchanged but needs 80 minutes.
- **Scoring.** One answer key for B and C, written before anything was scored (`slm/answer_keys.json`, `slm/score_answers.py`). An answer is a set of rows. SAWGraph and DSSTox IRIs are compared as they are, TDB-side things by label or reference number, numbers by value. Exact match is 1 when the two sets are equal. Precision, recall and F1 are over rows. Two empty sets score 1; one empty set against a non-empty one scores 0.
- **Graphs.** The human graph and each build's graph are loaded the same way: `base/maine_base_r2.nt.gz`, the ContaminOSO files, the build's `extension.ttl` and the TDB rows as the shared loader wrote them from the build's `mapping.json`. 15 of the 24 Qwen builds load. The human graph is run through B and C as the control.
- **Time limit.** 900 seconds per query in B and C, the limit the gold queries were first run with (`slm/exec_answers.py`). The time a query takes depends on the node the job lands on, so a query that hit the limit was run once more, with the same text; the second run counts if it finished within the same 900 seconds, and such cells are marked `§`. A query that needed more than 900 seconds twice counts as no answer.
- **Builders.** `27b-r2-s1` stands for `qwen3.5-27b-r2-s1` (round 2); `27b-s1` for `qwen3.5-27b-s1` (round 1).
- **Regenerate this file:** `python slm/make_comparison.py`. How the runs were made, with job numbers: `PROGRESS.md`, "Round 2, part 2".

## Limits that apply to every graph alike

- **pyoxigraph's parser rejects a prefixed name with two dots in its local part**, such as `kwgr:administrativeRegion.USA.23011`, the county in S3. This is valid SPARQL. The answerer is told the parser's error message and nothing else, so an answerer that keeps the prefixed form can use all three attempts on it. The gold query for S3 writes the IRI in full for the same reason.
- **`FILTER NOT EXISTS` is slow in pyoxigraph**: the gold queries for B2 and T4 need 562 and 351 seconds on the human graph. A query of the same shape on a larger or differently shaped build can pass the 900-second limit and then counts as no answer.
- **B5 has an empty answer.** Any run without a usable answer therefore matches it. B5 is kept out of every total and shown with its execution status.
- **A never-loaded build has no graph**, so none of the three methods can be applied to it.

_Generated 2026-12-05 12:37 MST by `slm/make_comparison.py`. Method A: 15 of 15 builds. Method B: 15 of 15 builds run. Method C: Gemma 4 31B 576 of 576 runs scored (576 made); Qwen3.5-27B 576 of 576 runs scored (576 made). Second runs of queries that hit the time limit still to be made: 0 in B, 0 in C._

## A. Alignment with the human ontology

Which classes and properties of the human ontology have a counterpart in the build, and the other way round. Two terms are counterparts when the two `mapping.json` files give them the same job: a class for the node of the same thing (a row, or a TDB column), or a property that carries the same TDB column or links the same two kinds of node. A counterpart may be a term the build reuses from SAWGraph or another vocabulary for that job (for example `coso:ofDSSToxSubstance` for the link from a row to its compound); the totals count only the terms each ontology declares itself. The human ontology has 15 terms of its own (4 classes, 4 object properties, 7 datatype properties). The three agreement columns count, among the human terms that have a counterpart, those whose counterpart has the same kind (class, object property, datatype property), the same place in the node structure, and (for datatype properties) the same datatype. The last two columns are copied from `results/metrics_r2/`: recall of TDB cells on 200 sampled rows, and the share of rows linked to the SAWGraph substance of their compound. Method and term-by-term detail: `slm/align.py`, `results/vs_human_r2/<builder>.json` (`A_alignment`).

| Builder | Build terms | Human terms with a counterpart (of 15) | Build terms with a counterpart | Recall | Precision | F1 | Same kind | Same structure | Same datatype | Tied to Schema.org, Wikidata or Data Commons | Reuse recall (TDB rows) | Join |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human (reference) | 15 | 15/15 | 15/15 | 1 | 1 | 1 | 15/15 | 15/15 | 7/7 | yes (Schema.org) | 1 | 1 |
| 27b-r2-s1 | 25 | 15/15 | 21/25 | 1 | 0.84 | 0.91 | 15/15 | 11/15 | 6/7 | no | 1 | 1 |
| 27b-r2-s2 | 14 | 13/15 | 13/14 | 0.87 | 0.93 | 0.90 | 11/13 | 7/13 | 4/5 | no | 0.99 | 1 |
| 27b-r2-s3 | 17 | 13/15 | 15/17 | 0.87 | 0.88 | 0.87 | 12/13 | 12/13 | 5/6 | no | 0.99 | 1 |
| 9b-r2-s1 | 23 | 14/15 | 19/23 | 0.93 | 0.83 | 0.88 | 13/14 | 12/14 | 7/7 | no | 1 | 0 |
| 9b-r2-s3 | 31 | 15/15 | 21/31 | 1 | 0.68 | 0.81 | 14/15 | 14/15 | 6/7 | no | 1 | 0 |
| 4b-r2-s1 | 23 | 13/15 | 20/23 | 0.87 | 0.87 | 0.87 | 13/13 | 9/13 | 4/5 | no | 1 | 1 |
| 4b-r2-s2 | 20 | 15/15 | 17/20 | 1 | 0.85 | 0.92 | 13/15 | 10/15 | 4/5 | no | 1 | 0 |
| 27b-s1 | 16 | 14/15 | 14/16 | 0.93 | 0.88 | 0.90 | 12/14 | 10/14 | 3/4 | no | 0.99 | 1 |
| 27b-s2 | 16 | 14/15 | 14/16 | 0.93 | 0.88 | 0.90 | 13/14 | 13/14 | 4/5 | no | 0.94 | 1 |
| 27b-s3 | 19 | 14/15 | 16/19 | 0.93 | 0.84 | 0.89 | 13/14 | 13/14 | 4/5 | no | 0.93 | 1 |
| 9b-s1 | 23 | 14/15 | 17/23 | 0.93 | 0.74 | 0.82 | 13/14 | 13/14 | 6/7 | no | 1 | 1 |
| 9b-s2 | 34 | 14/15 | 19/34 | 0.93 | 0.56 | 0.70 | 13/14 | 12/14 | 6/7 | no | 1 | 0 |
| 9b-s3 | 21 | 14/15 | 16/21 | 0.93 | 0.76 | 0.84 | 13/14 | 12/14 | 6/7 | no | 1 | 1 |
| 4b-s1 | 19 | 13/15 | 15/19 | 0.87 | 0.79 | 0.83 | 12/13 | 8/13 | 5/6 | no | 1 | 1 |
| 4b-s3 | 19 | 12/15 | 14/19 | 0.80 | 0.74 | 0.77 | 11/12 | 8/12 | 5/5 | no | 1 | 0 |
| 9b-r2-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |
| 4b-r2-s3 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |
| 2b-r2-s1 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |
| 2b-r2-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |
| 2b-r2-s3 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |
| 4b-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |
| 2b-s1 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |
| 2b-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |
| 2b-s3 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |

Detail per build:

| Builder | Human terms without a counterpart | Counterpart of another kind | Counterpart with another datatype | Build terms without a counterpart | Build terms the mapping never uses | Other outside vocabularies tied to its terms |
|---|---|---|---|---:|---:|---:|
| 27b-r2-s1 | none | none | year (human xsd:integer; build xsd:gYear) | 4 | 2 | none |
| 27b-r2-s2 | `Study`, `removalRaw` | `fromStudy`, `waterType` | year (human xsd:integer; build xsd:gYear) | 1 | 0 | none |
| 27b-r2-s3 | `Scale`, `removalRaw` | `hasScale` | year (human xsd:integer; build xsd:gYear) | 2 | 0 | none |
| 9b-r2-s1 | `Scale` | `hasScale` | none | 4 | 1 | none |
| 9b-r2-s3 | none | `ofSubstance` | year (human xsd:integer; build xsd:gYear) | 10 | 7 | `http://www.w3.org/ns/sosa/` |
| 4b-r2-s1 | `removalQualifier`, `removalRaw` | none | year (human xsd:integer; build xsd:gYear) | 3 | 1 | none |
| 4b-r2-s2 | none | `removalType`, `waterType` | year (human xsd:integer; build xsd:gYear) | 3 | 0 | none |
| 27b-s1 | `removalRaw` | `removalType`, `waterType` | year (human xsd:integer; build xsd:gYear) | 2 | 0 | none |
| 27b-s2 | `removalRaw` | `waterType` | year (human xsd:integer; build xsd:gYear) | 2 | 0 | `http://purl.org/dc/terms/` |
| 27b-s3 | `removalRaw` | `waterType` | year (human xsd:integer; build xsd:gYear) | 3 | 0 | none |
| 9b-s1 | `Scale` | `hasScale` | year (human xsd:integer; build xsd:gYear) | 6 | 5 | none |
| 9b-s2 | `Scale` | `hasScale` | year (human xsd:integer; build xsd:gYear) | 15 | 12 | none |
| 9b-s3 | `Scale` | `hasScale` | year (human xsd:integer; build xsd:gYear) | 5 | 3 | none |
| 4b-s1 | `Study`, `fromStudy` | `waterType` | year (human xsd:integer; build xsd:gYear) | 4 | 1 | none |
| 4b-s3 | `Scale`, `author`, `year` | `hasScale` | none | 5 | 4 | none |

## B. Rewritten gold queries

The gold query of each question that touches the TDB data (T1 to T4, B1 to B5) is rewritten for the build by `slm/port_query.py`: every human term is replaced by the build's term that carries the same TDB column or the same link, as read from the two `mapping.json` files, and nothing else changes. The rewritten query runs on the build's graph (pyoxigraph, 900 s limit) and its answer is scored against the human build's answer with `slm/answer_keys.json`. Queries: `results/sparql_r2/<builder>/<ID>.rq`; numbers: `results/vs_human_r2/<builder>.json` (`B_rewritten_gold_queries`). No query was written by hand (`results/sparql_r2/REVIEW.md`).

Cells give the F1 of the answer (1 = the same answer set as the human build). `X` = not expressible: the build has no term for a column or link the question needs, so there is no query and the score is 0. `*` = one property short: the query runs without one condition that the build cannot express. `t/o` = the query hit the time limit, `err` = it failed; both count as no answer (0). `§` = the query hit the limit in the first run and finished within the limit in its second run (table "Second run" below). `‡` = the build gives its substance nodes no name, so the condition "the compound is X" is written as a test on the SAWGraph IRIs that the crosswalk lists for X (`results/sparql_r2/REVIEW.md`, point 3). `(m)` = written by hand (none). B5 is reported apart, below.

| Builder | T1 | T2 | T3 | T4 | B1 | B2 | B3 | B4 | Expressible (of 8) | One property short | Not expressible | Exact match (of 8) | Mean F1 (8 questions) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human (positive control) | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 8 | 0 | 0 | 8/8 | 1 |
| 27b-r2-s1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 § | 1 | 8 | 0 | 0 | 8/8 | 1 |
| 27b-r2-s2 | 0.93 * ‡ | 1 ‡ | 0.81 | 1 * ‡ | 1 | 1 | 1 | 1 | 6 | 2 | 0 | 6/8 | 0.97 |
| 27b-r2-s3 | 0.93 * ‡ | 1 ‡ | 0.81 | 1 * ‡ | 1 | 1 | 1 | 1 | 6 | 2 | 0 | 6/8 | 0.97 |
| 9b-r2-s1 | 1 | 1 | 1 | 1 | X | X | X | X | 4 | 0 | 4 | 4/8 | 0.50 |
| 9b-r2-s3 | X | X | X | X | X | X | X | X | 0 | 0 | 8 | 0/8 | 0 |
| 4b-r2-s1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 8 | 0 | 0 | 8/8 | 1 |
| 4b-r2-s2 | 1 | 1 | 1 | 1 | X | X | X | X | 4 | 0 | 4 | 4/8 | 0.50 |
| 27b-s1 | 0.93 * ‡ | 1 ‡ | 0.81 | t/o * ‡ | 1 | t/o | 1 | 1 | 6 | 2 | 0 | 4/8 | 0.72 |
| 27b-s2 | 0.93 * | X | 1 | t/o * | 1 | t/o | 1 | 1 | 5 | 2 | 1 | 4/8 | 0.62 |
| 27b-s3 | 0.93 * ‡ | 1 ‡ | 0.81 | 1 * ‡ | 1 | t/o | 1 | 1 | 6 | 2 | 0 | 5/8 | 0.84 |
| 9b-s1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 8 | 0 | 0 | 8/8 | 1 |
| 9b-s2 | 1 | 1 | 1 | 1 | X | X | X | X | 4 | 0 | 4 | 4/8 | 0.50 |
| 9b-s3 | 1 | 1 | 1 | 1 | 1 | t/o | 1 | 1 | 8 | 0 | 0 | 7/8 | 0.88 |
| 4b-s1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 8 | 0 | 0 | 8/8 | 1 |
| 4b-s3 | X | X | X | X | X | X | X | X | 0 | 0 | 8 | 0/8 | 0 |
| 9b-r2-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |
| 4b-r2-s3 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-r2-s1 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-r2-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-r2-s3 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |
| 4b-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-s1 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-s3 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |

S1, S2 and S3 ask about SAWGraph only. Their gold queries use no TDB term, so the query text is the same for every build and nothing is rewritten. They were run once, on `qwen3.5-27b-r2-s3`: S1 ok, 17 rows, exact match 1; S2 ok, 1 rows, exact match 1; S3 ok, 94 rows, exact match 1. The SAWGraph part of the graph is the same file for every build, so the result is the same for all of them.

**B5 apart.** The human build's answer to B5 is empty (no process qualifies for every PFAS of the well), so a query that returns no rows scores 1, and so would a query that fails or times out. The status is therefore shown next to the score. A build that cannot express B5 scores 0.

| Builder | Label | Status | Seconds | Rows returned | Exact match |
|---|---|---|---:|---:|---:|
| human (positive control) | expressible | ok | 129.99 | 0 | 1 |
| 27b-r2-s1 | expressible | ok | 675.54 | 0 | 1 |
| 27b-r2-s2 | expressible | ok | 133.83 | 0 | 1 |
| 27b-r2-s3 | expressible | ok | 134.7 | 0 | 1 |
| 9b-r2-s1 | not expressible | no_query | – | – | 0 |
| 9b-r2-s3 | not expressible | no_query | – | – | 0 |
| 4b-r2-s1 | expressible | ok | 132.39 | 0 | 1 |
| 4b-r2-s2 | not expressible | no_query | – | – | 0 |
| 27b-s1 | expressible | ok | 488.08 | 0 | 1 |
| 27b-s2 | expressible | ok | 263.56 | 0 | 1 |
| 27b-s3 | expressible | timeout | 900 | – | 1 |
| 9b-s1 | expressible | ok | 520.56 | 0 | 1 |
| 9b-s2 | not expressible | no_query | – | – | 0 |
| 9b-s3 | expressible | timeout | 900 | – | 1 |
| 4b-s1 | expressible | ok | 519.39 | 0 | 1 |
| 4b-s3 | not expressible | no_query | – | – | 0 |

**Second run of the queries that hit the time limit.** How long a query takes depends on the node the job lands on: B3 of `27b-r2-s1` hit the 900 s limit on one node and finished in 223 s on another. Every rewritten query that hit the limit was therefore run once more, with the same query text, in a job with a 7,200 s limit. The rule is the same for every build: the second run counts if it finished within the same 900 s; then its answer is scored and the cell above is marked `§`. If it needed more than 900 s again, the cell stays `t/o` and scores 0, and the row below only shows what the longer limit gave. The first run is kept in `results/vs_human_r2/<builder>.json` (`B_rewritten_gold_queries`), the second next to it (`B_second_run_of_timeouts`, written by `slm/second_run.py`).

| Builder | Question | Node: first run → second run | Second run | Seconds | Rows returned | Exact match in the second run | F1 in the second run | Counts (within 900 s) |
|---|---|---|---|---:|---:|---:|---:|---:|
| 27b-r2-s1 | B3 | sc100 → scc003 | ok | 222.64 | 11 | 1 | 1 | yes § |
| 27b-s1 | T4 | sc015 → scg028 | timeout | 7200 | – | 0 | 0 | no, stays `t/o` |
| 27b-s1 | B2 | sc015 → scg028 | timeout | 7200 | – | 0 | 0 | no, stays `t/o` |
| 27b-s2 | T4 | scg028 → scc057 | timeout | 7200 | – | 0 | 0 | no, stays `t/o` |
| 27b-s2 | B2 | scg028 → scc057 | timeout | 7200 | – | 0 | 0 | no, stays `t/o` |
| 27b-s3 | B2 | scc050 → sc004 | timeout | 7200 | – | 0 | 0 | no, stays `t/o` |
| 27b-s3 | B5 | scc050 → sc004 | ok | 3422.11 | 0 | 1 | 1 | no, stays `t/o` |
| 9b-s3 | B2 | scc058 → sc004 | timeout | 7200 | – | 0 | 0 | no, stays `t/o` |
| 9b-s3 | B5 | scc058 → sc004 | ok | 3447.1 | 0 | 1 | 1 | no, stays `t/o` |

What each build is missing, as reported by the rewriting script:

| Builder | Question | Label | Missing column or link |
|---|---|---|---|
| 27b-r2-s2 | T1 | one property short | removal_raw |
| 27b-r2-s2 | T4 | one property short | removal_raw |
| 27b-r2-s3 | T1 | one property short | removal_raw |
| 27b-r2-s3 | T4 | one property short | removal_raw |
| 9b-r2-s1 | B1 | not expressible | link from a TDB row to the SAWGraph substance node |
| 9b-r2-s1 | B2 | not expressible | link from a TDB row to the SAWGraph substance node |
| 9b-r2-s1 | B3 | not expressible | link from a TDB row to the SAWGraph substance node |
| 9b-r2-s1 | B4 | not expressible | link from a TDB row to the SAWGraph substance node |
| 9b-r2-s1 | B5 | not expressible | link from a TDB row to the SAWGraph substance node |
| 9b-r2-s3 | T1 | not expressible | form_of_contaminant; removal_raw |
| 9b-r2-s3 | T2 | not expressible | reference_number; form_of_contaminant; treatmentProcess |
| 9b-r2-s3 | T3 | not expressible | form_of_contaminant |
| 9b-r2-s3 | T4 | not expressible | form_of_contaminant; scale; removal_raw |
| 9b-r2-s3 | B1 | not expressible | link from a TDB row to the SAWGraph substance node; treatmentProcess |
| 9b-r2-s3 | B2 | not expressible | link from a TDB row to the SAWGraph substance node |
| 9b-r2-s3 | B3 | not expressible | link from a TDB row to the SAWGraph substance node |
| 9b-r2-s3 | B4 | not expressible | link from a TDB row to the SAWGraph substance node; treatmentProcess |
| 9b-r2-s3 | B5 | not expressible | link from a TDB row to the SAWGraph substance node; treatmentProcess |
| 4b-r2-s2 | B1 | not expressible | link from a TDB row to the SAWGraph substance node |
| 4b-r2-s2 | B2 | not expressible | link from a TDB row to the SAWGraph substance node |
| 4b-r2-s2 | B3 | not expressible | link from a TDB row to the SAWGraph substance node |
| 4b-r2-s2 | B4 | not expressible | link from a TDB row to the SAWGraph substance node |
| 4b-r2-s2 | B5 | not expressible | link from a TDB row to the SAWGraph substance node |
| 27b-s1 | T1 | one property short | removal_raw |
| 27b-s1 | T4 | one property short | removal_raw |
| 27b-s2 | T1 | one property short | removal_raw |
| 27b-s2 | T2 | not expressible | reference_number |
| 27b-s2 | T4 | one property short | removal_raw |
| 27b-s3 | T1 | one property short | removal_raw |
| 27b-s3 | T4 | one property short | removal_raw |
| 9b-s2 | B1 | not expressible | link from a TDB row to the SAWGraph substance node |
| 9b-s2 | B2 | not expressible | link from a TDB row to the SAWGraph substance node |
| 9b-s2 | B3 | not expressible | link from a TDB row to the SAWGraph substance node |
| 9b-s2 | B4 | not expressible | link from a TDB row to the SAWGraph substance node |
| 9b-s2 | B5 | not expressible | link from a TDB row to the SAWGraph substance node |
| 4b-s3 | T1 | not expressible | form_of_contaminant; removal_raw |
| 4b-s3 | T2 | not expressible | reference_number; treatmentProcess; scale |
| 4b-s3 | T3 | not expressible | treatmentProcess; scale; water |
| 4b-s3 | T4 | not expressible | form_of_contaminant; removal_raw |
| 4b-s3 | B1 | not expressible | link from a TDB row to the SAWGraph substance node; removal_type; removal_value |
| 4b-s3 | B2 | not expressible | link from a TDB row to the SAWGraph substance node |
| 4b-s3 | B3 | not expressible | link from a TDB row to the SAWGraph substance node |
| 4b-s3 | B4 | not expressible | link from a TDB row to the SAWGraph substance node; removal_value; removal_type |
| 4b-s3 | B5 | not expressible | link from a TDB row to the SAWGraph substance node; removal_type; removal_value |

## C. LLM answerer

An LLM that has never seen the gold queries writes its own SPARQL query for each question and each graph, three times (seeds 1 to 3). Its prompt holds the question with its definitions, the SAWGraph example, the prefix list and the names of the answer columns (the same text for every graph), then the build's `extension.ttl` and the triples of the same three TDB rows as the build loaded them. It gets no `mapping.json`, no gold query, no gold answer and no result. It may try up to three times; the only feedback is the parser's error message. The final query runs on the graph (900 s limit; a timeout, an error or no query counts as no answer) and is scored against the human build's answer. Primary answerer: `google/gemma-4-31B-it`; second answerer: `Qwen/Qwen3.5-27B` (`slm/answerers.json`, `slm/answerer_config.json`). The human graph is the control: it shows what the answerer can do on the ground-truth graph itself. Runs: `results/answerer_r2/<answerer>/<graph>/`.

Cells are the number of seeds with exactly the human build's answer, out of the seeds scored so far. † marks a question that the answerer gets wrong on the human graph in all three seeds: too hard for this answerer, whatever the graph. B5 is reported apart.

§ marks a cell with at least one seed whose query hit the 900 s limit in its first run and finished within the limit in its second run. As in method B, a query that hit the limit was run once more with the same text and the same limit, because the time a query takes depends on the node; the second run is the one scored, and the first is kept in the run file (`first_execution`, `first_score`). The counts are under "Run facts".

### Gemma 4 31B: seeds with an exact match

| Graph | S1 | S2 | S3 † | T1 | T2 | T3 | T4 | B1 | B2 | B3 † | B4 † | Exact runs | Mean F1 | Exact runs, questions without † |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human (control) | 3/3 | 3/3 | 0/3 | 3/3 | 3/3 | 3/3 | 3/3 | 1/3 | 2/3 | 0/3 | 0/3 | 21/33 | 0.65 | 21/24 |
| 27b-r2-s1 | 2/3 | 3/3 | 0/3 | 3/3 | 3/3 | 3/3 | 3/3 | 2/3 | 3/3 | 0/3 | 0/3 | 22/33 | 0.70 | 22/24 |
| 27b-r2-s2 | 2/3 | 3/3 | 0/3 | 0/3 | 3/3 | 0/3 | 0/3 | 2/3 | 2/3 | 0/3 | 0/3 | 12/33 | 0.56 | 12/24 |
| 27b-r2-s3 | 2/3 | 2/3 | 0/3 | 0/3 | 3/3 | 0/3 | 0/3 | 2/3 | 2/3 | 0/3 | 0/3 | 11/33 | 0.51 | 11/24 |
| 9b-r2-s1 | 3/3 | 3/3 | 0/3 | 0/3 | 3/3 | 3/3 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 15/33 | 0.46 | 15/24 |
| 9b-r2-s3 | 2/3 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 3/3 | 0/3 | 0/3 | 8/33 | 0.24 | 8/24 |
| 4b-r2-s1 | 2/3 | 3/3 | 0/3 | 0/3 | 1/3 | 0/3 | 0/3 | 0/3 | 1/3 | 0/3 | 0/3 | 7/33 | 0.28 | 7/24 |
| 4b-r2-s2 | 2/3 | 3/3 | 0/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 17/33 | 0.52 | 17/24 |
| 27b-s1 | 2/3 | 3/3 | 0/3 | 0/3 | 3/3 | 0/3 | 0/3 | 3/3 | 0/3 | 0/3 | 0/3 | 11/33 | 0.56 | 11/24 |
| 27b-s2 | 0/3 | 2/3 | 0/3 | 0/3 | 3/3 | 3/3 | 1/3 | 2/3 | 0/3 | 0/3 | 1/3 | 12/33 | 0.50 | 11/24 |
| 27b-s3 | 3/3 | 3/3 | 0/3 | 0/3 | 3/3 | 0/3 | 0/3 | 2/3 | 2/3 | 0/3 | 0/3 | 13/33 | 0.57 | 13/24 |
| 9b-s1 | 3/3 | 3/3 | 0/3 | 1/3 | 2/3 | 3/3 | 1/3 | 0/3 | 3/3 | 0/3 | 0/3 | 16/33 | 0.50 | 16/24 |
| 9b-s2 | 3/3 | 3/3 | 0/3 | 0/3 | 3/3 | 3/3 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 15/33 | 0.46 | 15/24 |
| 9b-s3 | 3/3 | 2/3 | 0/3 | 3/3 | 3/3 | 3/3 | 3/3 | 2/3 | 1/3 | 0/3 | 0/3 | 20/33 | 0.62 | 20/24 |
| 4b-s1 | 2/3 | 3/3 | 0/3 | 2/3 | 0/3 | 3/3 | 2/3 | 2/3 | 3/3 | 0/3 | 0/3 | 17/33 | 0.56 | 17/24 |
| 4b-s3 | 1/3 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 4/33 | 0.14 | 4/24 |
| 9b-r2-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 4b-r2-s3 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-r2-s1 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-r2-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-r2-s3 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 4b-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-s1 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-s3 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |

Too hard for this answerer (†): S3, B3, B4.

### Gemma 4 31B: mean F1 over the seeds

| Graph | S1 | S2 | S3 | T1 | T2 | T3 | T4 | B1 | B2 | B3 | B4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human (control) | 1 | 1 | 0 | 1 | 1 | 1 | 1 | 0.33 | 0.67 | 0 | 0.20 |
| 27b-r2-s1 | 0.67 | 1 | 0 | 1 | 1 | 1 | 1 | 0.67 | 1 | 0 | 0.40 |
| 27b-r2-s2 | 0.67 | 1 | 0 | 0.94 | 1 | 0.85 | 0 | 0.67 | 0.67 | 0 | 0.40 |
| 27b-r2-s3 | 0.67 | 0.67 | 0 | 0.93 | 1 | 0.85 | 0 | 0.67 | 0.67 | 0 | 0.20 |
| 9b-r2-s1 | 1 | 1 | 0 | 0 | 1 | 1 | 1 | 0 | 0.07 | 0 | 0 |
| 9b-r2-s3 | 0.67 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 |
| 4b-r2-s1 | 0.67 | 1 | 0 | 0 | 0.33 | 0.62 | 0 | 0 | 0.48 | 0 | 0 |
| 4b-r2-s2 | 0.67 | 1 | 0 | 1 | 1 | 1 | 1 | 0 | 0.07 | 0 | 0 |
| 27b-s1 | 0.67 | 1 | 0 | 0.94 | 1 | 0.85 | 0 | 1 | 0 | 0 | 0.65 |
| 27b-s2 | 0 | 0.67 | 0 | 0.94 | 1 | 1 | 0.87 | 0.67 | 0 | 0 | 0.33 |
| 27b-s3 | 1 | 1 | 0 | 0.93 | 1 | 0.85 | 0 | 0.67 | 0.67 | 0 | 0.20 |
| 9b-s1 | 1 | 1 | 0 | 0.33 | 0.67 | 1 | 0.33 | 0 | 1 | 0 | 0.20 |
| 9b-s2 | 1 | 1 | 0 | 0 | 1 | 1 | 1 | 0 | 0.07 | 0 | 0 |
| 9b-s3 | 1 | 0.67 | 0 | 1 | 1 | 1 | 1 | 0.67 | 0.33 | 0 | 0.20 |
| 4b-s1 | 0.67 | 1 | 0 | 0.99 | 0 | 1 | 0.67 | 0.67 | 1 | 0 | 0.20 |
| 4b-s3 | 0.33 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0.21 | 0 | 0 |

### Qwen3.5-27B: seeds with an exact match

| Graph | S1 | S2 | S3 | T1 | T2 | T3 | T4 | B1 † | B2 | B3 † | B4 † | Exact runs | Mean F1 | Exact runs, questions without † |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human (control) | 1/3 | 2/3 | 2/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0/3 | 2/3 | 0/3 | 0/3 | 19/33 | 0.60 | 19/24 |
| 27b-r2-s1 | 1/3 | 2/3 | 1/3 | 3/3 | 3/3 | 3/3 | 3/3 | 1/3 | 3/3 | 0/3 | 0/3 | 20/33 | 0.61 | 19/24 |
| 27b-r2-s2 | 2/3 | 3/3 | 2/3 | 0/3 | 3/3 | 0/3 | 0/3 | 0/3 | 3/3 | 0/3 | 0/3 | 13/33 | 0.56 | 13/24 |
| 27b-r2-s3 | 2/3 | 3/3 | 1/3 | 0/3 | 3/3 | 0/3 | 0/3 | 1/3 | 3/3 | 0/3 | 0/3 | 13/33 | 0.56 | 12/24 |
| 9b-r2-s1 | 0/3 | 3/3 | 1/3 | 0/3 | 1/3 | 3/3 | 3/3 | 1/3 | 0/3 | 0/3 | 0/3 | 12/33 | 0.38 | 11/24 |
| 9b-r2-s3 | 2/3 | 3/3 | 1/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 3/3 | 0/3 | 0/3 | 9/33 | 0.27 | 9/24 |
| 4b-r2-s1 | 3/3 | 2/3 | 3/3 | 0/3 | 0/3 | 1/3 | 0/3 | 0/3 | 2/3 | 0/3 | 0/3 | 11/33 | 0.37 | 11/24 |
| 4b-r2-s2 | 1/3 | 2/3 | 1/3 | 1/3 | 2/3 | 3/3 | 2/3 | 0/3 | 0/3 | 0/3 | 0/3 | 12/33 | 0.38 | 12/24 |
| 27b-s1 | 3/3 | 3/3 | 2/3 | 0/3 | 3/3 | 0/3 | 0/3 | 1/3 | 3/3 | 0/3 | 0/3 | 15/33 | 0.65 | 14/24 |
| 27b-s2 | 3/3 | 3/3 | 1/3 | 0/3 | 3/3 | 3/3 | 2/3 | 0/3 | 1/3 | 0/3 | 0/3 | 16/33 | 0.57 | 16/24 |
| 27b-s3 | 1/3 | 3/3 | 1/3 | 0/3 | 3/3 | 0/3 | 0/3 | 0/3 | 3/3 | 0/3 | 0/3 | 11/33 | 0.50 | 11/24 |
| 9b-s1 | 3/3 | 3/3 | 2/3 | 2/3 | 0/3 | 2/3 | 2/3 | 1/3 | 3/3 | 0/3 | 0/3 | 18/33 | 0.55 | 17/24 |
| 9b-s2 | 2/3 | 3/3 | 1/3 | 0/3 | 0/3 | 2/3 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 11/33 | 0.35 | 11/24 |
| 9b-s3 | 3/3 | 2/3 | 3/3 | 3/3 | 2/3 | 3/3 | 3/3 | 1/3 | 3/3 | 0/3 | 0/3 | 23/33 | 0.72 | 22/24 |
| 4b-s1 | 3/3 | 3/3 | 2/3 | 3/3 | 1/3 | 3/3 | 3/3 | 0/3 | 3/3 | 0/3 | 0/3 | 21/33 | 0.64 | 21/24 |
| 4b-s3 | 2/3 | 3/3 | 0/3 | 1/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 6/33 | 0.19 | 6/24 |
| 9b-r2-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 4b-r2-s3 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-r2-s1 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-r2-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-r2-s3 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 4b-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-s1 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-s2 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 2b-s3 | no graph to compare |  |  |  |  |  |  |  |  |  |  |  |  |  |

Too hard for this answerer (†): B1, B3, B4.

### Qwen3.5-27B: mean F1 over the seeds

| Graph | S1 | S2 | S3 | T1 | T2 | T3 | T4 | B1 | B2 | B3 | B4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human (control) | 0.33 | 0.67 | 0.67 | 1 | 1 | 1 | 1 | 0.27 | 0.67 | 0 | 0 |
| 27b-r2-s1 | 0.33 | 0.67 | 0.33 | 1 | 1 | 1 | 1 | 0.33 | 1 | 0 | 0 |
| 27b-r2-s2 | 0.67 | 1 | 0.67 | 0.94 | 1 | 0.85 | 0 | 0 | 1 | 0 | 0 |
| 27b-r2-s3 | 0.67 | 1 | 0.33 | 0.94 | 1 | 0.85 | 0 | 0.33 | 1 | 0 | 0 |
| 9b-r2-s1 | 0 | 1 | 0.33 | 0 | 0.33 | 1 | 1 | 0.33 | 0.21 | 0 | 0 |
| 9b-r2-s3 | 0.67 | 1 | 0.33 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 |
| 4b-r2-s1 | 1 | 0.67 | 1 | 0 | 0 | 0.58 | 0 | 0 | 0.81 | 0 | 0 |
| 4b-r2-s2 | 0.33 | 0.67 | 0.33 | 0.33 | 0.67 | 1 | 0.67 | 0 | 0.21 | 0 | 0 |
| 27b-s1 | 1 | 1 | 0.67 | 0.94 | 1 | 0.85 | 0.10 | 0.60 | 1 | 0 | 0 |
| 27b-s2 | 1 | 1 | 0.33 | 0.94 | 1 | 1 | 0.67 | 0 | 0.33 | 0 | 0 |
| 27b-s3 | 0.33 | 1 | 0.35 | 0.94 | 1 | 0.85 | 0 | 0 | 1 | 0 | 0 |
| 9b-s1 | 1 | 1 | 0.67 | 0.67 | 0 | 0.67 | 0.67 | 0.33 | 1 | 0 | 0 |
| 9b-s2 | 0.67 | 1 | 0.33 | 0 | 0 | 0.67 | 1 | 0 | 0.21 | 0 | 0 |
| 9b-s3 | 1 | 0.67 | 1 | 1 | 0.67 | 1 | 1 | 0.60 | 1 | 0 | 0 |
| 4b-s1 | 1 | 1 | 0.67 | 1 | 0.33 | 1 | 1 | 0 | 1 | 0 | 0 |
| 4b-s3 | 0.67 | 1 | 0 | 0.33 | 0 | 0 | 0 | 0 | 0.14 | 0 | 0 |

### B5 apart

The human build's answer to B5 is empty, so a run scores 1 when its query returns no rows, and also when it has no usable answer (no query, a timeout, an error, or columns that cannot be matched). The three cases are counted separately.

| Graph | Gemma 4 31B: exact | Gemma 4 31B: query ran, no rows | Gemma 4 31B: no usable answer | Gemma 4 31B: returned rows | Qwen3.5-27B: exact | Qwen3.5-27B: query ran, no rows | Qwen3.5-27B: no usable answer | Qwen3.5-27B: returned rows |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| human (control) | 3/3 | 3 | 0 | 0 | 3/3 | 1 | 2 | 0 |
| 27b-r2-s1 | 3/3 | 3 | 0 | 0 | 3/3 | 0 | 3 | 0 |
| 27b-r2-s2 | 3/3 | 2 | 1 | 0 | 3/3 | 1 | 2 | 0 |
| 27b-r2-s3 | 3/3 | 3 | 0 | 0 | 3/3 | 1 | 2 | 0 |
| 9b-r2-s1 | 3/3 | 1 | 2 | 0 | 3/3 | 3 | 0 | 0 |
| 9b-r2-s3 | 3/3 | 2 | 1 | 0 | 3/3 | 2 | 1 | 0 |
| 4b-r2-s1 | 3/3 | 3 | 0 | 0 | 3/3 | 2 | 1 | 0 |
| 4b-r2-s2 | 3/3 | 1 | 2 | 0 | 3/3 | 1 | 2 | 0 |
| 27b-s1 | 3/3 | 1 | 2 | 0 | 3/3 | 3 | 0 | 0 |
| 27b-s2 | 3/3 | 1 | 2 | 0 | 3/3 | 1 | 2 | 0 |
| 27b-s3 | 3/3 | 3 | 0 | 0 | 3/3 | 3 | 0 | 0 |
| 9b-s1 | 3/3 | 0 | 3 | 0 | 3/3 | 0 | 3 | 0 |
| 9b-s2 | 3/3 | 2 | 1 | 0 | 3/3 | 2 | 1 | 0 |
| 9b-s3 | 3/3 | 1 | 2 | 0 | 3/3 | 1 | 2 | 0 |
| 4b-s1 | 3/3 | 0 | 3 | 0 | 2/3 | 1 | 1 | 1 |
| 4b-s3 | 3/3 | 3 | 0 | 0 | 3/3 | 2 | 1 | 0 |

### Run facts

| Answerer | Runs made (of expected) | Final query parses | Used 1 attempt | 2 attempts | 3 attempts | Runs executed and scored | Executed ok | Hit the 900 s limit in the first run | of these: finished in the second run § | of these: hit the limit again | of these: second run not made yet | Error | No query | Columns not usable | Median output tokens per run |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Gemma 4 31B | 576/576 | 490 | 462 | 23 | 91 | 576 | 461 | 30 | 1 | 29 | 0 | 0 | 86 | 0 | 3574 |
| Qwen3.5-27B | 576/576 | 502 | 397 | 78 | 101 | 576 | 477 | 25 | 0 | 25 | 0 | 0 | 74 | 0 | 9340 |

"Executed ok" includes the runs that finished in their second run. A run that hit the limit twice counts as no answer.

The Qwen answerer's runs were made by two jobs working through the graphs from opposite ends (3194354 and 3196667). They met on `qwen3.5-27b-s2`: eight of its runs (B3 seeds 1 to 3, B4 seeds 1 and 2, T2 seeds 1 and 2, T4 seed 1) were made by both jobs with the same prompt and seed, and the files hold the copy that finished last. For two more (B5 seeds 1 and 2) a second copy was still being generated when all 576 runs existed and the jobs were stopped (11:47 MST): the run file and its query are from the copy that finished, and the `attempt_1` files in that run's `log/` folder are from the unfinished copy.

## B and C side by side

The eight questions that both methods score per build (T1 to T4, B1 to B4). B is one query per question; C is three seeds per question, so up to 24 runs per graph and answerer.

| Graph | B: exact (of 8) | B: mean F1 | C, Gemma: exact runs | C, Gemma: mean F1 | C, Qwen answerer: exact runs | C, Qwen answerer: mean F1 |
|---|---:|---:|---:|---:|---:|---:|
| human (control) | 8/8 | 1 | 15/24 | 0.65 | 14/24 | 0.62 |
| 27b-r2-s1 | 8/8 | 1 | 17/24 | 0.76 | 16/24 | 0.67 |
| 27b-r2-s2 | 6/8 | 0.97 | 7/24 | 0.57 | 6/24 | 0.47 |
| 27b-r2-s3 | 6/8 | 0.97 | 7/24 | 0.54 | 7/24 | 0.51 |
| 9b-r2-s1 | 4/8 | 0.50 | 9/24 | 0.38 | 8/24 | 0.36 |
| 9b-r2-s3 | 0/8 | 0 | 3/24 | 0.12 | 3/24 | 0.12 |
| 4b-r2-s1 | 8/8 | 1 | 2/24 | 0.18 | 3/24 | 0.17 |
| 4b-r2-s2 | 4/8 | 0.50 | 12/24 | 0.51 | 8/24 | 0.36 |
| 27b-s1 | 4/8 | 0.72 | 6/24 | 0.56 | 7/24 | 0.56 |
| 27b-s2 | 4/8 | 0.62 | 10/24 | 0.60 | 9/24 | 0.49 |
| 27b-s3 | 5/8 | 0.84 | 7/24 | 0.54 | 6/24 | 0.47 |
| 9b-s1 | 8/8 | 1 | 10/24 | 0.44 | 10/24 | 0.42 |
| 9b-s2 | 4/8 | 0.50 | 9/24 | 0.38 | 5/24 | 0.23 |
| 9b-s3 | 7/8 | 0.88 | 15/24 | 0.65 | 15/24 | 0.66 |
| 4b-s1 | 8/8 | 1 | 12/24 | 0.57 | 13/24 | 0.54 |
| 4b-s3 | 0/8 | 0 | 0/24 | 0.03 | 1/24 | 0.06 |

Per question: B exact match (1, 0, or X for not expressible) · Gemma seeds exact · Qwen answerer seeds exact. § = scored from the second run of a query that hit the time limit in its first run.

| Graph | T1 | T2 | T3 | T4 | B1 | B2 | B3 | B4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| human (control) | 1 · 3/3 · 3/3 | 1 · 3/3 · 3/3 | 1 · 3/3 · 3/3 | 1 · 3/3 · 3/3 | 1 · 1/3 · 0/3 | 1 · 2/3 · 2/3 | 1 · 0/3 · 0/3 | 1 · 0/3 · 0/3 |
| 27b-r2-s1 | 1 · 3/3 · 3/3 | 1 · 3/3 · 3/3 | 1 · 3/3 · 3/3 | 1 · 3/3 · 3/3 | 1 · 2/3 · 1/3 | 1 · 3/3 · 3/3 | 1 § · 0/3 · 0/3 | 1 · 0/3 · 0/3 |
| 27b-r2-s2 | 0 · 0/3 · 0/3 | 1 · 3/3 · 3/3 | 0 · 0/3 · 0/3 | 1 · 0/3 · 0/3 | 1 · 2/3 · 0/3 | 1 · 2/3 · 3/3 | 1 · 0/3 · 0/3 | 1 · 0/3 · 0/3 |
| 27b-r2-s3 | 0 · 0/3 · 0/3 | 1 · 3/3 · 3/3 | 0 · 0/3 · 0/3 | 1 · 0/3 · 0/3 | 1 · 2/3 · 1/3 | 1 · 2/3 · 3/3 | 1 · 0/3 · 0/3 | 1 · 0/3 · 0/3 |
| 9b-r2-s1 | 1 · 0/3 · 0/3 | 1 · 3/3 · 1/3 | 1 · 3/3 · 3/3 | 1 · 3/3 · 3/3 | X · 0/3 · 1/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 |
| 9b-r2-s3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 | X · 3/3 · 3/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 |
| 4b-r2-s1 | 1 · 0/3 · 0/3 | 1 · 1/3 · 0/3 | 1 · 0/3 · 1/3 | 1 · 0/3 · 0/3 | 1 · 0/3 · 0/3 | 1 · 1/3 · 2/3 | 1 · 0/3 · 0/3 | 1 · 0/3 · 0/3 |
| 4b-r2-s2 | 1 · 3/3 · 1/3 | 1 · 3/3 · 2/3 | 1 · 3/3 · 3/3 | 1 · 3/3 · 2/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 |
| 27b-s1 | 0 · 0/3 · 0/3 | 1 · 3/3 · 3/3 | 0 · 0/3 · 0/3 | 0 · 0/3 · 0/3 | 1 · 3/3 · 1/3 | 0 · 0/3 · 3/3 | 1 · 0/3 · 0/3 | 1 · 0/3 · 0/3 |
| 27b-s2 | 0 · 0/3 · 0/3 | X · 3/3 · 3/3 | 1 · 3/3 · 3/3 | 0 · 1/3 · 2/3 | 1 · 2/3 · 0/3 | 0 · 0/3 · 1/3 | 1 · 0/3 · 0/3 | 1 · 1/3 · 0/3 |
| 27b-s3 | 0 · 0/3 · 0/3 | 1 · 3/3 · 3/3 | 0 · 0/3 · 0/3 | 1 · 0/3 · 0/3 | 1 · 2/3 · 0/3 | 0 · 2/3 · 3/3 | 1 · 0/3 · 0/3 | 1 · 0/3 · 0/3 |
| 9b-s1 | 1 · 1/3 · 2/3 | 1 · 2/3 · 0/3 | 1 · 3/3 · 2/3 | 1 · 1/3 · 2/3 | 1 · 0/3 · 1/3 | 1 · 3/3 · 3/3 | 1 · 0/3 · 0/3 | 1 · 0/3 · 0/3 |
| 9b-s2 | 1 · 0/3 · 0/3 | 1 · 3/3 · 0/3 | 1 · 3/3 · 2/3 | 1 · 3/3 · 3/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 |
| 9b-s3 | 1 · 3/3 · 3/3 | 1 · 3/3 · 2/3 | 1 · 3/3 · 3/3 | 1 · 3/3 · 3/3 | 1 · 2/3 · 1/3 | 0 · 1/3 · 3/3 | 1 · 0/3 · 0/3 | 1 · 0/3 · 0/3 |
| 4b-s1 | 1 · 2/3 · 3/3 | 1 · 0/3 · 1/3 | 1 · 3/3 · 3/3 | 1 · 2/3 · 3/3 | 1 · 2/3 · 0/3 | 1 · 3/3 · 3/3 | 1 · 0/3 · 0/3 | 1 · 0/3 · 0/3 |
| 4b-s3 | X · 0/3 · 1/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 | X · 0/3 · 0/3 |

## The two answerers on the 27B builds

The second answerer is the model that made the 27B builds. Eleven questions (B5 apart), so up to 33 runs per graph and answerer. Per-question cells: Gemma seeds exact · Qwen answerer seeds exact.

| Graph | Gemma: exact runs | Gemma: mean F1 | Qwen answerer: exact runs | Qwen answerer: mean F1 | S1 | S2 | S3 | T1 | T2 | T3 | T4 | B1 | B2 | B3 | B4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human (control) | 21/33 | 0.65 | 19/33 | 0.60 | 3/3 · 1/3 | 3/3 · 2/3 | 0/3 · 2/3 | 3/3 · 3/3 | 3/3 · 3/3 | 3/3 · 3/3 | 3/3 · 3/3 | 1/3 · 0/3 | 2/3 · 2/3 | 0/3 · 0/3 | 0/3 · 0/3 |
| 27b-r2-s1 | 22/33 | 0.70 | 20/33 | 0.61 | 2/3 · 1/3 | 3/3 · 2/3 | 0/3 · 1/3 | 3/3 · 3/3 | 3/3 · 3/3 | 3/3 · 3/3 | 3/3 · 3/3 | 2/3 · 1/3 | 3/3 · 3/3 | 0/3 · 0/3 | 0/3 · 0/3 |
| 27b-r2-s2 | 12/33 | 0.56 | 13/33 | 0.56 | 2/3 · 2/3 | 3/3 · 3/3 | 0/3 · 2/3 | 0/3 · 0/3 | 3/3 · 3/3 | 0/3 · 0/3 | 0/3 · 0/3 | 2/3 · 0/3 | 2/3 · 3/3 | 0/3 · 0/3 | 0/3 · 0/3 |
| 27b-r2-s3 | 11/33 | 0.51 | 13/33 | 0.56 | 2/3 · 2/3 | 2/3 · 3/3 | 0/3 · 1/3 | 0/3 · 0/3 | 3/3 · 3/3 | 0/3 · 0/3 | 0/3 · 0/3 | 2/3 · 1/3 | 2/3 · 3/3 | 0/3 · 0/3 | 0/3 · 0/3 |
| 27b-s1 | 11/33 | 0.56 | 15/33 | 0.65 | 2/3 · 3/3 | 3/3 · 3/3 | 0/3 · 2/3 | 0/3 · 0/3 | 3/3 · 3/3 | 0/3 · 0/3 | 0/3 · 0/3 | 3/3 · 1/3 | 0/3 · 3/3 | 0/3 · 0/3 | 0/3 · 0/3 |
| 27b-s2 | 12/33 | 0.50 | 16/33 | 0.57 | 0/3 · 3/3 | 2/3 · 3/3 | 0/3 · 1/3 | 0/3 · 0/3 | 3/3 · 3/3 | 3/3 · 3/3 | 1/3 · 2/3 | 2/3 · 0/3 | 0/3 · 1/3 | 0/3 · 0/3 | 1/3 · 0/3 |
| 27b-s3 | 13/33 | 0.57 | 11/33 | 0.50 | 3/3 · 1/3 | 3/3 · 3/3 | 0/3 · 1/3 | 0/3 · 0/3 | 3/3 · 3/3 | 0/3 · 0/3 | 0/3 · 0/3 | 2/3 · 0/3 | 2/3 · 3/3 | 0/3 · 0/3 | 0/3 · 0/3 |

## Builds with no graph to compare

9 of the 24 Qwen builds never loaded, so there is no graph to query and no mapping the loader accepted: `qwen3.5-9b-r2-s2`, `qwen3.5-4b-r2-s3`, `qwen3.5-2b-r2-s1`, `qwen3.5-2b-r2-s2`, `qwen3.5-2b-r2-s3`, `qwen3.5-4b-s2`, `qwen3.5-2b-s1`, `qwen3.5-2b-s2`, `qwen3.5-2b-s3`. They appear in the tables as "no graph to compare".

