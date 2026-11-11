# EPA Drinking Water Treatability Database (TDB) pull

Data pulled from the EPA TDB (https://tdb.epa.gov/tdb) for SER 531 at ASU.
The site has no bulk download, so `tdb_pull.py` uses the JSON API that the site's own pages call.
It is public data and needs no account or API key.

Pulled November 2026: 69 contaminants, 515 treatment processes, 12,948 data rows.

## Running it

```
pip install requests
python tdb_pull.py                 # pull everything (skips anything already in tdb_dump/raw/)
python tdb_pull.py --only 11020    # only these contaminant ids
```

The script waits 0.5 s before each request and retries with backoff when one fails.
It can be resumed: anything already saved in `raw/` is skipped, and the CSVs are rebuilt from `raw/` at the end of every run.

## Output (`tdb_dump/`)

| File | What it is |
|---|---|
| `raw/` | The API's JSON, unchanged. One file per contaminant (`cont_<contid>.json`) and one per contaminant + process (`proc_<contid>_<contprocessid>.json`). This is the archive copy. |
| `contaminants.csv` | One row per contaminant, with overview fields |
| `treatments.csv` | Treatment processes listed for each contaminant |
| `properties.csv` | Chemical and physical properties |
| `removal_data.csv` | One row per data row. `removal_raw` is split into `removal_qualifier` + `removal_value` when it is a single number. `all_fields` holds every column's raw value as JSON, and `all_fields_clean` holds the cleaned values. |
| `pfas_compounds.csv` | PFAS member compounds and CAS numbers, parsed from the PFAS overview text |
| `failed.csv` | Anything that errored in the last run (empty for this pull) |

## Notes on the data

- HTML tooltip cells are replaced by their title text. Other HTML is stripped.
- REMOVAL ranges such as `>93 to >98#` and blank cells get no `removal_value`.
- All PFAS are a single contaminant (contid 11020). The specific compound for each row is in `form_of_contaminant`.
- In `pfas_compounds.csv`:
  - `source` is `contDesc` (parsed), `added manually` (PFOS and PFOA, checked on EPA CompTox) or `UNPARSED` (lines worded differently).
  - The overview text appears to label perfluoropentane sulfonic acid as "PFHeS" and perfluoroethane sulfonate as "PFPeS". As a result, data rows marked `PFPeS` match the ethane compound's CAS. Check this before relying on it.
- `tdb_dump_*_run.log` are the console output of the pull runs.
