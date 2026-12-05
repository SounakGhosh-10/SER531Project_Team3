# Review notes for the rewritten gold queries (method B)

Written by Claude (AI) for the people who own the gold queries. It lists what a reviewer should check; it holds no result.

## Hand-written queries

**None.** All 110 query files in `results/sparql_r2/<builder>/` were written by the script `slm/port_query.py` from the two `mapping.json` files (`"method": "script"` in each `port.json`). Where the script could not fill a place, the question is labelled "one property short" or "not expressible"; no query was written by hand to fill the gap, no answer value is hard-coded, and no other column or string parsing stands in for a missing one.

The three files in `results/sparql_r2/sawgraph_only/` are not rewritten: `S1.rq` and `S2.rq` are copies of the human team's files, and `S3.rq` is `results/gold_r2/proposed/S3.rq` (the county IRI written in full). They use no TDB term and are the same for every build.

## What the script did, per build and question

E = expressible, 1 = one property short, X = not expressible (no file).

| Builder | T1 | T2 | T3 | T4 | B1 | B2 | B3 | B4 | B5 | Query files |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `human` | E | E | E | E | E | E | E | E | E | 9 |
| `qwen3.5-27b-r2-s1` | E | E | E | E | E | E | E | E | E | 9 |
| `qwen3.5-27b-r2-s2` | 1 | E | E | 1 | E | E | E | E | E | 9 |
| `qwen3.5-27b-r2-s3` | 1 | E | E | 1 | E | E | E | E | E | 9 |
| `qwen3.5-9b-r2-s1` | E | E | E | E | X | X | X | X | X | 4 |
| `qwen3.5-9b-r2-s3` | X | X | X | X | X | X | X | X | X | 0 |
| `qwen3.5-4b-r2-s1` | E | E | E | E | E | E | E | E | E | 9 |
| `qwen3.5-4b-r2-s2` | E | E | E | E | X | X | X | X | X | 4 |
| `qwen3.5-27b-s1` | 1 | E | E | 1 | E | E | E | E | E | 9 |
| `qwen3.5-27b-s2` | 1 | X | E | 1 | E | E | E | E | E | 8 |
| `qwen3.5-27b-s3` | 1 | E | E | 1 | E | E | E | E | E | 9 |
| `qwen3.5-9b-s1` | E | E | E | E | E | E | E | E | E | 9 |
| `qwen3.5-9b-s2` | E | E | E | E | X | X | X | X | X | 4 |
| `qwen3.5-9b-s3` | E | E | E | E | E | E | E | E | E | 9 |
| `qwen3.5-4b-s1` | E | E | E | E | E | E | E | E | E | 9 |
| `qwen3.5-4b-s3` | X | X | X | X | X | X | X | X | X | 0 |

## Decisions a reviewer should look at

1. **Source of each rewritten query.** T1 to T4, B1, B2 and B4 start from the human team's files. B3 starts from `results/gold_r2/proposed/B3.rq` (the same conditions in subqueries; byte-identical result on the human graph), because the form of `B3.rq` needs 80 minutes in pyoxigraph. B5 starts from `results/gold_r2/proposed/B5.rq` ("qualifies for every PFAS of the well"), because `B5.rq` answers another reading of the question.
2. **Display columns that need TDB terms are left out, for every build.** The gold queries also return columns that are not part of the answer key: process and study nodes, counts, and in T2 the author, year and study label. The rewritten queries return the answer columns of `slm/answer_keys.json`; the SAWGraph label of the substance and the ordering are kept where the gold query has them (B2, B3, B4). This is a change beyond swapping terms. It is the same for every build, the human control included; whether the control reproduces every gold answer is reported in `results/COMPARISON_r2.md` (first row of table B).
   **Constants stay in the triple pattern.** A test "column = constant" is written as the gold queries write it (`ext:hasScale ext:BenchScale`, `rdfs:label "GenX"`): with the build's individual, or with the literal typed as the build's mapping declares. A first version wrote a variable and a `FILTER` and dropped the label line of B2, B3 and B4; it returned the same rows on the human graph but ran 3 to 18 times slower in pyoxigraph, so three questions of the control hit the time limit (jobs 3196001 and 3196558). No build was run with that version.
3. **A compound test through the crosswalk IRIs.** Some builds link a row to the SAWGraph substance node and give that node no name of their own. For a condition "the compound is PFOA" the script then tests that the row's substance node is one of the SAWGraph IRIs that `build_pack/substance_crosswalk.csv` lists for the compound, in place of a test on a name. It uses the same link (row to substance node) and no other column. Used in: `qwen3.5-27b-r2-s2`: T1, T2, T4; `qwen3.5-27b-r2-s3`: T1, T2, T4; `qwen3.5-27b-s1`: T1, T2, T4; `qwen3.5-27b-s3`: T1, T2, T4. Without this rule those questions would lose the compound condition (T1 and T4 would be not expressible, T2 one property short). The rule is marked ‡ in `results/COMPARISON_r2.md`.
4. **One property short.** The query is written without the one condition the build cannot express and is scored as it is. In every case here the missing condition is the one on `removal_raw` (T1 and T4 keep rows whose raw removal text is not empty).
5. **Steps through shared nodes.** A step from a node shared by many rows (a study, a process) is taken only if the mapping and `loader/tdb_pfas.csv` show that it leads to one node; otherwise it would mix rows, and the column counts as missing.
6. **Queries use full IRIs**, not prefixed names, because pyoxigraph's parser rejects a prefixed name with two dots in its local part.
7. **Second run of a query that hit the time limit (added 5 December, 09:20).** The first run of B3 on `qwen3.5-27b-r2-s1` hit the 900 s limit on node `sc100` (job 3197364); the same query file finished in 223 s on node `scc003` (job 3198820). The time a query takes depends on the node. Every rewritten query that hit the limit was therefore run once more, unchanged, in a job with a 7,200 s limit (jobs 3198820 to 3198824). The second run counts if it finished within the same 900 s; its rows are in `<ID>.second_run.result.csv`, and `results/COMPARISON_r2.md` marks the cell `§`. A query that needed more than 900 s again stays a timeout and scores 0; what the longer limit gave is listed in `results/COMPARISON_r2.md` and does not count. No query text was changed for the second run. The first run stays in `results/vs_human_r2/<builder>.json` (`B_rewritten_gold_queries`), the second next to it (`B_second_run_of_timeouts`, `slm/second_run.py`). The answerer queries of method C get the same second run with the same limit (`slm/exec_answers.py`).

## What each build is missing

| Builder | Question | Label | Missing column or link |
|---|---|---|---|
| `qwen3.5-27b-r2-s2` | T1 | one property short | removal_raw |
| `qwen3.5-27b-r2-s2` | T4 | one property short | removal_raw |
| `qwen3.5-27b-r2-s3` | T1 | one property short | removal_raw |
| `qwen3.5-27b-r2-s3` | T4 | one property short | removal_raw |
| `qwen3.5-9b-r2-s1` | B1 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-9b-r2-s1` | B2 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-9b-r2-s1` | B3 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-9b-r2-s1` | B4 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-9b-r2-s1` | B5 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-9b-r2-s3` | T1 | not expressible | form_of_contaminant; removal_raw |
| `qwen3.5-9b-r2-s3` | T2 | not expressible | reference_number; form_of_contaminant; treatmentProcess |
| `qwen3.5-9b-r2-s3` | T3 | not expressible | form_of_contaminant |
| `qwen3.5-9b-r2-s3` | T4 | not expressible | form_of_contaminant; scale; removal_raw |
| `qwen3.5-9b-r2-s3` | B1 | not expressible | link from a TDB row to the SAWGraph substance node; treatmentProcess |
| `qwen3.5-9b-r2-s3` | B2 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-9b-r2-s3` | B3 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-9b-r2-s3` | B4 | not expressible | link from a TDB row to the SAWGraph substance node; treatmentProcess |
| `qwen3.5-9b-r2-s3` | B5 | not expressible | link from a TDB row to the SAWGraph substance node; treatmentProcess |
| `qwen3.5-4b-r2-s2` | B1 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-4b-r2-s2` | B2 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-4b-r2-s2` | B3 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-4b-r2-s2` | B4 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-4b-r2-s2` | B5 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-27b-s1` | T1 | one property short | removal_raw |
| `qwen3.5-27b-s1` | T4 | one property short | removal_raw |
| `qwen3.5-27b-s2` | T1 | one property short | removal_raw |
| `qwen3.5-27b-s2` | T2 | not expressible | reference_number |
| `qwen3.5-27b-s2` | T4 | one property short | removal_raw |
| `qwen3.5-27b-s3` | T1 | one property short | removal_raw |
| `qwen3.5-27b-s3` | T4 | one property short | removal_raw |
| `qwen3.5-9b-s2` | B1 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-9b-s2` | B2 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-9b-s2` | B3 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-9b-s2` | B4 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-9b-s2` | B5 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-4b-s3` | T1 | not expressible | form_of_contaminant; removal_raw |
| `qwen3.5-4b-s3` | T2 | not expressible | reference_number; treatmentProcess; scale |
| `qwen3.5-4b-s3` | T3 | not expressible | treatmentProcess; scale; water |
| `qwen3.5-4b-s3` | T4 | not expressible | form_of_contaminant; removal_raw |
| `qwen3.5-4b-s3` | B1 | not expressible | link from a TDB row to the SAWGraph substance node; removal_type; removal_value |
| `qwen3.5-4b-s3` | B2 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-4b-s3` | B3 | not expressible | link from a TDB row to the SAWGraph substance node |
| `qwen3.5-4b-s3` | B4 | not expressible | link from a TDB row to the SAWGraph substance node; removal_value; removal_type |
| `qwen3.5-4b-s3` | B5 | not expressible | link from a TDB row to the SAWGraph substance node; removal_type; removal_value |
