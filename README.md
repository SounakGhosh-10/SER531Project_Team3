# SER 531 project data

Data for *Human-Engineered versus LLM-Generated Ontologies as LLM Context over the Open Knowledge Network* (SER 531, ASU). There are two sources:

- **SAWGraph** (four PFAS-related graphs on the Open Knowledge Network), Maine extract → `sawgraph_dump/`, ontologies → `ontologies/`
- **EPA Drinking Water Treatability Database (TDB)** → `tdb_dump/`

[KNOWLEDGE_GRAPHS.md](KNOWLEDGE_GRAPHS.md) checks the graphs named in the proposal against the live OKN. Read it before writing gold queries: it covers public water systems vs private wells, the CAS ↔ DTXSID crosswalk, and missing spatial links.

[SUMMARY.md](SUMMARY.md) gives an overview of the project and the main results table.

# Setup: rebuild the knowledge graph and run the queries (Deliverable 3)

These steps rebuild the integrated knowledge graph of the final report (10,586,467 triples) and run its twelve SPARQL queries. They need no account, no key and no GPU.

They were run on 6 December 2026 from a clean copy of this branch, in a new Python environment, on a Windows 11 laptop with 16 GB of memory and Python 3.12. The times below are from that run. The commands are the same on Linux and macOS.

## What you need

- git and Python 3.12
- Internet access, for step 3 only
- About 6 GB of free disk space: 105 MB for the two base graph files and about 5 GB for the query store

## Steps

**1. Get the code and the reference build.** The code is on the `slm-builds-r2` branch. The human-engineered reference build (ontology, mapping, loaded data and the twelve query files) is on the `human-build-v2` branch, and the last command checks it out into a folder next to the repo.

```
git clone https://github.com/SounakGhosh-10/SER531Project_Team3.git
cd SER531Project_Team3
git checkout slm-builds-r2
git worktree add ../human-build-v2 origin/human-build-v2
```

**2. Create the Python environment.**

```
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install rdflib==7.6.0 pyoxigraph==0.5.13 requests numpy
```

**3. Build the SAWGraph base graph.** The base graph is too large for git, so two scripts pull it from the public OKN endpoints (`https://apps.okn.us/<graph>/sparql`). Run them in this order, because the second one reads the file the first one writes.

```
python base/build_base.py          # about 3 minutes, writes base/maine_base.nt.gz    (10,063,579 triples)
python base/build_base_r2.py       # about 7 minutes, writes base/maine_base_r2.nt.gz (10,544,900 triples)
```

Each script prints the SHA-256 of its file at the end. On 6 December 2026 both files came out byte for byte the same as the ones the report was computed on:

| File | SHA-256 |
|---|---|
| `base/maine_base.nt.gz` | `3ca77a1392e2ea166f0afbeb12e08041cfef777fc74be59f48c5079639505224` |
| `base/maine_base_r2.nt.gz` | `5a5f560479d8fb67557bba1312ea114fa980842fd7d16936e276bdbc9d781fcc` |

A different checksum means the data at the endpoints has changed since then, and answers can then differ from the report. The scripts also rewrite `base/base_summary.json`, `base/base_r2_summary.json` and `base/README_r2.md` with the new date and path, which git will show as modified.

**4. Load the TDB rows with the human mapping (optional).** The `human-build-v2` branch already contains the loader's output, `builds/human/tdb_data.ttl`. To produce it again from the ontology and the mapping:

```
python loader/load_tdb.py ../human-build-v2/builds/human
```

It ends with `Loaded 3783 rows -> 40792 triples`. The six warnings about terms outside the namespace are expected: five are Schema.org terms and one is `skos:closeMatch`, the links to the upper-level ontology.

**5. Run the queries.** The first command builds the query store on disk from the four parts of the graph and then runs the twelve query files of the human team. The second runs the three corrected query files (see the table below).

```
python slm/run_queries.py --graph human --work ../human-build-v2/builds/human --queries ../human-build-v2/builds/human/queries --out ../kg_out/gold --timeout 900 --store-root ../kg_out/store
python slm/run_queries.py --graph human --work ../human-build-v2/builds/human --queries results/gold_r2/proposed --out ../kg_out/proposed --timeout 900 --store-root ../kg_out/store
```

The first line of output gives the size of the graph, which should read `'quads': 10586467` with `'base': 10544900, 'contaminoso': 674, 'extension': 101, 'tdb_data': 40792`. Each query then prints one line with its status, running time and number of rows, and writes `<ID>.csv` (the result table) and `<ID>.json` to the output folder.

**6. Compare with the stored answers.** The answers the report uses are in `results/gold_r2/` and `results/gold_r2/proposed/`. Each `<ID>.csv` written in step 5 should hold the same rows as the file of the same name there.

## What to expect from step 5

Building the query store took about 2 minutes, the first command about 30 minutes in all and the second about 7. The question numbers are the ones the final report uses.

| Query file | Question | Result | Seconds |
|---|---|---|---:|
| `S1.rq` | 1 | 17 rows | 2 |
| `S2.rq` | 2 | 1 row, the count 30 | 34 |
| `S3.rq` | 3 | error `expected OPTIONAL` (see below) | 0 |
| `T1.rq` | 4 | 19 rows | 0 |
| `T2.rq` | 5 | 2 rows, the same answer twice | 0 |
| `T3.rq` | 6 | 26 rows | 0 |
| `T4.rq` | 7 | 2 rows | 298 |
| `B1.rq` | 8 | 3 rows | 2 |
| `B2.rq` | 9 | 6 rows | 464 |
| `B3.rq` | 10 | stopped at the 900 second limit (see below) | 900 |
| `B4.rq` | 11 | 10 rows, five substances under two names each | 24 |
| `B5.rq` | 12 | 48 rows (see below) | 81 |
| `proposed/S3.rq` | 3 | 94 rows | 0 |
| `proposed/B3.rq` | 10 | 11 rows, six substances | 242 |
| `proposed/B5.rq` | 12 | 0 rows, the empty answer the report gives | 166 |

Every query that finished returned the same rows as its stored file.

Three of the human team's files have a corrected form in `results/gold_r2/proposed/`, and the reasons are in [results/gold_r2/README.md](results/gold_r2/README.md):

- **`S3.rq`** is valid SPARQL, but pyoxigraph 0.5.13 does not parse a prefixed name with two dots in it. The corrected file writes that one identifier in full.
- **`B3.rq`** is correct but needs about 80 minutes in pyoxigraph. The corrected file has the same conditions in subqueries and returns the same rows.
- **`B5.rq`** lists the qualifying processes compound by compound. The corrected file returns a process only if it qualifies for every compound of the well that has TDB rows, which is the reading the report uses.

## Look at the graphs and query them in a browser

After step 3, two more commands start a local web page for all sixteen graphs (the human graph and the fifteen Qwen graphs that load). You choose a graph, inspect its ontology and its data as nodes and links, and run SPARQL on it, with a second graph next to it if you want to compare. [app/README.md](app/README.md) describes it.

```
python app/build_store.py     # once: about 1 minute, writes app/store/ (2.5 GB)
python app/server.py          # then open http://127.0.0.1:8531
```

## The rest of the experiment

The 24 Qwen builds, the evaluation of every build and the two answering models ran on GPU nodes of ASU's Sol cluster and are not part of the steps above. The job scripts are in `slm/jobs/`, the log of every step in [PROGRESS.md](PROGRESS.md), and the result tables in `results/` ([results/COMPARISON_r2.md](results/COMPARISON_r2.md) is the main one). The ontology files are in `submission/owl/`. The checks made on 6 December 2026 with the steps above are recorded in `results/gold_r2/checks_2026-12-06/`.

# Build experiment (November 13 deliverable)

The human team and four Qwen3.5 models (2B, 4B, 9B and 27B) do the same task: extend ContaminOSO so the TDB's PFAS rows join SAWGraph.

| Path | What it is |
|---|---|
| `build_pack/` | The task and its inputs, identical for every builder. It covers six competency questions, the TDB schema with 20 sample rows, the substance crosswalk, real SAWGraph triples and the mapping format. |
| `build_pack/HUMAN_ARM.md` | Step-by-step instructions for the human build |
| `loader/load_tdb.py` | Shared loader and validator. It turns a builder's `extension.ttl` + `mapping.json` into RDF for all 3,783 rows (`loader/tdb_pfas.csv`). Needs `pip install rdflib`. |
| `prompts/sol_slm_builds.md` | The Claude Code prompt that runs the Qwen builds and the evaluation on Sol (account `grp_bshettah`) |
| `make_build_pack.py` | Regenerates the data files in `build_pack/` and `loader/` from `tdb_dump/` and `sawgraph_dump/` |

Each build goes in `builds/<builder>/`. The human build goes on the `human-build` branch and the Qwen builds on `slm-builds`.

**Round 2 (Deliverable 3, due 6 December 2026).** The question list is back to twelve (`build_pack/competency_questions.md`; the six-question file is kept as `competency_questions_round1.md`). The human team's tasks, split between Jason, Sairaj and Aarchi, are in `build_pack/HUMAN_ARM_ROUND2.md`, and their build goes on the `human-build-v2` branch. The prompt for the Qwen reruns on Sol is `prompts/sol_slm_builds_round2.md`, and those builds go on `slm-builds-r2`.

# SAWGraph (OKN) pull

`sawgraph_pull.py` sends one SPARQL query per table to the public OKN endpoints (`https://apps.okn.us/<graph>/sparql`). Each query is limited to Maine. No account or key is needed.

Pulled November 2026: 835,598 PFAS observations, 10,395 sample points, 6,402 public water systems, 12,271 facilities, 32,243 flow paths.

```
pip install requests
python sawgraph_pull.py                          # pull everything (skips tables already saved)
python sawgraph_pull.py --only facilities naics  # just these tables
python sawgraph_pull.py --force                  # pull again even if saved
```

The full run takes about 10 minutes. Responses are gzip-compressed, and the big tables are saved as `.csv.gz`. The last step builds `tdb_substance_crosswalk.csv` from `sawgraph_dump/` and `tdb_dump/`.

| Graph | Endpoint | Tables |
|---|---|---|
| SAWGraph PFAS KG | `sawgraph` | `observations`, `samples`, `sample_points`, `sites`, `substances`, `dataset_substances` |
| SAWGraph Hydrology KG | `hydrologykg` | `public_water_systems`, `flowpaths`, `flowpath_s2` |
| SAWGraph FRS KG | `fiokg` | `facilities`, `naics` |
| SAWGraph Spatial KG | `spatialkg` | `admin_regions` |

Column details and caveats are in [KNOWLEDGE_GRAPHS.md](KNOWLEDGE_GRAPHS.md) §5. `sawgraph_pull_run.log` is the console output of the pull.

`ontologies/` holds the ContaminOSO and FIO Turtle files from github.com/SAWGraph, saved as `<repo>__<path>`. These are the files the proposal extends and gives to the LLM builders.

# EPA Drinking Water Treatability Database (TDB) pull

Data pulled from the EPA TDB (https://tdb.epa.gov/tdb) for SER 531 at ASU.
The site has no bulk download, so `tdb_pull.py` uses the JSON API that the site's own pages call.
It is public data and needs no account or API key.

Pulled November 2026: 69 contaminants, 515 treatment processes, 12,948 data rows.

## Running the TDB pull

```
pip install requests
python tdb_pull.py                 # pull everything (skips anything already in tdb_dump/raw/)
python tdb_pull.py --only 11020    # only these contaminant ids
```

The script waits 0.5 s before each request and retries with backoff when one fails.
It can be resumed: anything already saved in `raw/` is skipped, and the CSVs are rebuilt from `raw/` at the end of every run.

## TDB output (`tdb_dump/`)

| File | What it is |
|---|---|
| `raw/` | The API's JSON, unchanged. One file per contaminant (`cont_<contid>.json`) and one per contaminant + process (`proc_<contid>_<contprocessid>.json`). This is the archive copy. |
| `contaminants.csv` | One row per contaminant, with overview fields |
| `treatments.csv` | Treatment processes listed for each contaminant |
| `properties.csv` | Chemical and physical properties |
| `removal_data.csv` | One row per data row. `removal_raw` is split into `removal_qualifier` + `removal_value` when it is a single number. `all_fields` holds every column's raw value as JSON, and `all_fields_clean` holds the cleaned values. |
| `pfas_compounds.csv` | PFAS member compounds and CAS numbers, parsed from the PFAS overview text |
| `failed.csv` | Anything that errored in the last run (empty for this pull) |

## Notes on the TDB data

- HTML tooltip cells are replaced by their title text. Other HTML is stripped.
- REMOVAL ranges such as `>93 to >98#` and blank cells get no `removal_value`.
- All PFAS are a single contaminant (contid 11020). The specific compound for each row is in `form_of_contaminant`.
- In `pfas_compounds.csv`:
  - `source` is `contDesc` (parsed), `added manually` (PFOS and PFOA, checked on EPA CompTox) or `UNPARSED` (lines worded differently).
  - The overview text appears to label perfluoropentane sulfonic acid as "PFHeS" and perfluoroethane sulfonate as "PFPeS". As a result, data rows marked `PFPeS` match the ethane compound's CAS. Check this before relying on it.
- `tdb_dump_*_run.log` are the console output of the pull runs.
