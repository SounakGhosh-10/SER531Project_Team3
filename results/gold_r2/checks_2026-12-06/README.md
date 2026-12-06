# Checks of the gold queries on 6 December 2026

Written by Claude (AI) on 6 December 2026. These are the records behind three statements of the final report: that the corrected query for question 3 returns the same rows as the human team's file on the public endpoint, that the answers were recomputed from the pulled tables, and that 127 measured values are skipped by the numeric test of the queries. Everything here ran on a laptop (Windows 11, Python 3.12, pyoxigraph 0.5.13), not on Sol. Question numbers are the ones the report uses (1 to 3 are S1 to S3, 4 to 7 are T1 to T4, 8 to 12 are B1 to B5).

## 1. Rerun of the queries on a rebuilt graph

The base graph was rebuilt from the public endpoints with `base/build_base.py` and `base/build_base_r2.py`. Both files have the SHA-256 recorded in `base/README.md` and `base/README_r2.md`, so the rebuilt graph is the graph of the report (10,586,467 triples). The twelve query files of the human build and the three files in `results/gold_r2/proposed/` were then run with `slm/run_queries.py` and a limit of 900 seconds, as described in the setup section of the top-level `README.md`.

Result (`verify_rerun.txt`, part A): every query that finished returned the same rows as its stored file in `results/gold_r2/` or `results/gold_r2/proposed/`. `S3.rq` gave the known parser error and `B3.rq` hit the limit, as in the first run on Sol.

## 2. Answers recomputed from the pulled tables

`recompute_from_tables.py` computes the answer of each question from `sawgraph_dump/`, `loader/tdb_pfas.csv` and `build_pack/substance_crosswalk.csv`. It uses no SPARQL, no ontology and no graph, so it is independent of the queries and of `slm/evaluate.py`, which works from the base graph. Its output is `recompute.json`.

Result (`verify_rerun.txt`, part B): the recomputed answer equals the query's answer for all twelve questions. The numbers stated in the report were compared with these outputs separately and agree. This includes the details of question 12: two wells with 24 distinct PFAS, 23 of them with TDB rows, 12 with at least one qualifying process and 11 with none, and granular activated carbon qualifying for 11.

One count differs. For question 11 the tables give 9,044 PFOA detections at private wells and 8,002 for PFHpA, and the query gives 9,041 and 8,001. The five substances, their order and their medians are the same. The reason is in the next section.

## 3. Measured values that the numeric test skips

`illformed_values.py` counts the measured values of the base graph for which `isNumeric` is false although the text is a number (`illformed_values.txt`). There are 127. Each is written in exponent notation, for example `9.64e-06`, under the datatype `xsd:decimal`, which does not allow that form. They come from the endpoint in this form. The gold queries define a detection as a result with a numeric value, so these 127 results are not counted as detections.

Since the recomputation in section 2 counts them and still gives the same answers, no answer of the twelve questions changes. Only the detection counts of question 11 are lower than the tables give, by 3 for PFOA and by 1 for PFHpA.

## 4. Question 3 on the public endpoint

`check_s3_endpoint.py` runs `S3.rq` of the human build and `results/gold_r2/proposed/S3.rq` on `https://apps.okn.us/fiokg/sparql` (`s3_endpoint.txt`).

Result: the two files differ in one line, the county identifier written in full. On the endpoint both return the same 94 rows, with 21 facilities and 90 pairs of facility and industry code. The facilities and pairs are also those of `results/gold_r2/proposed/S3.csv` and of `sawgraph_dump/facilities.csv`.

The rows of the endpoint differ from `proposed/S3.csv` in one column of five rows. The endpoint returns the name "Manufacturing" for the industry codes `NAICS-32` and `NAICS-33`, and the base graph holds no name for these two codes (`base/README_r2.md` explains which industry codes are in the base graph). The answer key of question 3 compares the facility and the industry code and not the name, so the answer is the same.

The same check was first run earlier on 6 December 2026, before the report was written, with the same result. The output kept here is from the second run.

## Files

| File | What it is |
|---|---|
| `verify_rerun.py`, `verify_rerun.txt` | Compares the rerun with the stored result files and with `recompute.json` |
| `recompute_from_tables.py`, `recompute.json` | The answers computed from the pulled tables |
| `illformed_values.py`, `illformed_values.txt` | The count of measured values that fail the numeric test |
| `check_s3_endpoint.py`, `s3_endpoint.txt` | Question 3 on the public endpoint |
