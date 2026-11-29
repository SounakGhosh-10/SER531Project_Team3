# SER 531 project data

Data for *Human-Engineered versus LLM-Generated Ontologies as LLM Context over the Open Knowledge Network* (SER 531, ASU). There are two sources:

- **SAWGraph** (four PFAS-related graphs on the Open Knowledge Network), Maine extract → `sawgraph_dump/`, ontologies → `ontologies/`
- **EPA Drinking Water Treatability Database (TDB)** → `tdb_dump/`

[KNOWLEDGE_GRAPHS.md](KNOWLEDGE_GRAPHS.md) checks the graphs named in the proposal against the live OKN. Read it before writing gold queries: it covers public water systems vs private wells, the CAS ↔ DTXSID crosswalk, and missing spatial links.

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
