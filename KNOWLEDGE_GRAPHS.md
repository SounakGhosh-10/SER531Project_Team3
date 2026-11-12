# Knowledge graphs in the proposal: checked against the live OKN

This note checks the knowledge graphs named in our proposal
(*Human-Engineered versus LLM-Generated Ontologies as LLM Context over the Open Knowledge Network*)
against what is actually published on the Open Knowledge Network (OKN) as of 11 November 2026.
Every number below comes from a query against the public SPARQL endpoints or from the files in `sawgraph_dump/`.

**Short answer:** yes, SAWGraph is the right graph to build on. The four graphs, both ontologies, the DTXSID identifiers and the Maine focus all check out.
Four things in the plan need to change before we write gold SPARQL queries:

1. CQ1 and CQ3 ask about **public water systems**, but the PFAS observations come almost entirely from **private wells**.
2. The TDB ↔ SAWGraph link is **not a clean CAS join**. It needs a curated crosswalk, which `sawgraph_pull.py` now builds.
3. **56% of Maine sample points (30% of observations) have no direct county or S2 link** in the graph.
4. "Above the federal limit" needs a fixed threshold, a unit conversion and a note about compliance dates.

## 1. What the proposal names

| Proposal says | OKN graph (registry shortname) | Endpoint | Size (registry) | Status |
|---|---|---|---|---|
| PFAS sample observations | SAWGraph PFAS KG (`sawgraph`) | `https://apps.okn.us/sawgraph/sparql` | 161.3M triples | ✅ found |
| Sites and the hydrologic network | SAWGraph Hydrology KG (`hydrologykg`) | `https://apps.okn.us/hydrologykg/sparql` | 521.6M triples | ✅ found |
| Regulated facilities with NAICS codes | SAWGraph FRS KG (`fiokg`) | `https://apps.okn.us/fiokg/sparql` | 294.9M triples | ✅ found |
| (spatial backbone, implied by "four linked graphs") | SAWGraph Spatial KG (`spatialkg`) | `https://apps.okn.us/spatialkg/sparql` | 437.2M triples | ✅ found |
| ContaminOSO ontology | `http://w3id.org/coso/v1/contaminoso` ([GitHub](https://github.com/SAWGraph/contaminoso)) | – | – | ✅ downloaded to `ontologies/` |
| FIO ontology | `http://w3id.org/fio/v1/fio` ([GitHub](https://github.com/SAWGraph/fio)) | – | – | ✅ downloaded to `ontologies/` |
| EPA Treatability Database | not on OKN | `https://tdb.epa.gov/tdb` | – | ✅ already in `tdb_dump/` |

The four graphs link through shared IRIs:

- **Places:** S2 level-13 cells and KnowWhereGraph / Data Commons administrative regions.
- **Public water systems:** Geoconnex PWS IRIs, `http://geoconnex.us/ref/pws/<PWSID>`.
- **Chemicals:** DSSTox IRIs, `http://w3id.org/DSSTox/v1/<DTXSID>`.

## 2. Claims in the proposal, checked

| Claim | Result |
|---|---|
| "SAWGraph, four linked graphs on OKN" | ✅ `sawgraph`, `spatialkg`, `hydrologykg`, `fiokg`, all listed in the registry with SPARQL endpoints. |
| "Proto-OKN … more than forty graphs" | ✅ The registry lists 57 graphs. |
| Records "PFAS sample observations" | ✅ 1,041,420 observations, typed `coso:ContaminantSampleObservation`. |
| "Regulated facilities with NAICS industry codes" | ✅ EPA FRS facilities, `fio:ofIndustry` → NAICS (2017 and 2022). Maine has 12,271 facilities placed in a county (plus 46 linked only to the state). 3,890 have NAICS codes and 365 are flagged `epa-frs:EPA-PFAS-Facility`. |
| "The hydrologic network connecting them" | ✅ NHDPlus V2 flow paths with `hyf:downstreamFlowPath` and its transitive closure (`hyf:downstreamFlowPathTC`, 408M triples). HUC region 01 (New England, all of Maine) is covered. 32,243 flow paths sit in Maine's basins (HUC4 0101–0106). |
| "We scope the graph to Maine, where SAWGraph's sampling is densest" | ✅ 835,598 observations are in Maine (833,201 from Maine DEP's EGAD plus 2,397 from WQP). The next state, Minnesota (FIPS 27), has 80,819, so Maine has about 10×. Only two datasets feed the PFAS KG: Maine EGAD and the national Water Quality Portal. |
| "TDB is keyed by CAS numbers, which map to the DTXSID identifiers SAWGraph uses" | ⚠️ Partly true. Observations do carry DTXSIDs (`coso:ofDSSToxSubstance`), but a plain CAS join reaches TDB data for only 91.0% of Maine detections and misses the anion forms entirely. The crosswalk gets 98.7%. See §3.2. |
| "Sites and water systems where they were taken" | ⚠️ Sites yes, water systems barely. See §3.1. |
| "ContaminOSO defines 42 classes around a SOSA-style observation pattern" | ⚠️ The current core file (`contaminoso_core.ttl`, v1, modified 2026-04-20) declares 36 `coso:` classes plus 7 reused SOSA/GeoSPARQL classes (43 total). The 42 probably comes from the FOIS 2025 paper's version. Cite the version or say "about 40". |
| "SAWGraph's own spatial ontology adapts KnowWhereGraph's" | ✅ The Spatial KG uses the KWG ontology (`stko-kwg.geog.ucsb.edu/lod/ontology/`) and KWG S2 cells. |
| FIO "reasoner-validated pattern for NAICS industry classification" | ✅ `fio.ttl` plus the NAICS hierarchy via `fio:subcodeOf`. (Reasoner validation itself was not re-run here.) |

## 3. Problems to fix before writing gold queries

### 3.1 "Water systems" means something different in the data

The PFAS KG has no public-water-system compliance data: no SDWIS violations and no UCMR 5 results. Maine EGAD sampling is mostly private wells. Maine EGAD observations by sampled feature type:

| Feature type | Observations | Sample points |
|---|---:|---:|
| Private water supply well | 543,273 | 4,480 |
| Monitoring well | 52,071 | 1,248 |
| Treatment system | 49,428 | 162 |
| **Public water supply well** | **2,750** | **90** |
| (others: soil, streams, fish, …) | rest | rest |

By sample material, only 2,858 observations (94 sample points) are labelled DRINKING WATER. Groundwater accounts for 609,496.

The 6,402 Maine public water systems (name, county, population served, source type, CWS/NTNCWS/TNCWS) are in the **Hydrology KG**, not the PFAS KG. Only **57 PWSIDs** are attached to EGAD sites, and only **11** of those have a numeric PFOS result. Some of those sites are landfills or the Loring AFB base-wide site, so their PFOS values come from monitoring wells, not treated water. The 86,700 ng/L maximum at the Fairfield PWS site is one example.

**What to change.** CQ1 and CQ3 as written will return about 10 systems, and only after filtering by sample material. Options:

- (a) Reword them around "drinking-water wells (private and public)". Recommended; it keeps us inside OKN data.
- (b) Add EPA UCMR 5 PWS results as a third source.

Either way, filter on material type (`DRINKING WATER`, `TREATED WATER`, coso:`TreatedWaterSample` / `RawWaterSample`) or on feature type (`PRIVATE WATER SUPPLY WELL`, `PUBLIC WATER SUPPLY WELL`). Do not count every sample at a site.

### 3.2 The identifier join needs a crosswalk

A naive TDB CAS → SAWGraph DTXSID join fails for several reasons:

- **EGAD stores CAS numbers without dashes** (`1763231`). WQP and DSSTox use dashes (`1763-23-1`).
- **Acid and anion forms are separate DTXSIDs with no link between them.** EGAD's `PFOS` parameter maps to `DTXSID80108992` (perfluorooctanesulfonate, which has no CAS in the graph). `PFOS_A` maps to `DTXSID3031864` (the acid, CAS 1763-23-1). The same split exists for PFOA, PFHxS, PFNA and others. A PFOS query on one DTXSID silently drops the other.
- **The TDB sometimes lists a salt or isomer CAS.** For example, GenX is listed as the ammonium salt 62037-80-3, and N-MeFOSAA as 909405-48-7.
- **54,992 Maine observations (6.6%) have no DTXSID,** only a dataset-specific parameter. Almost all of the detected ones (35,687 of 192,652 detections) are aggregate sums: `SUM_PFOA_PFOS`, `SUM_OF_6_PFAS` and `SUM_OF_5_PFAS`. Leave them out when counting individual compounds, or concentrations get counted twice.
- **The TDB's own labels are off for one compound.** Its overview text gives PFPeS's CAS to a "PFHeS" entry that has no data rows; the 56 rows are filed under "PFPeS".

`sawgraph_pull.py` builds `sawgraph_dump/tdb_substance_crosswalk.csv`. It matches in order:

1. CAS (digits only), falling back to the acronym when the CAS lands on a TDB form with no rows.
2. Acronym.
3. A short hand-checked alias list (GenX/HFPO-DA, ADONA, N-MeFOSAA, 6:2 and 8:2 Cl-PFESA, PFTeDA).
4. Anion → acid by name.

The `match_method` column records which step matched each substance.

**Coverage.** 72 substances are detected in Maine (156,965 individual-compound detections). Measured as the share of those detections whose substance reaches at least one TDB removal row:

| Join | Coverage |
|---|---:|
| Plain CAS join | 91.0% |
| Full crosswalk | 98.7% (49 of 72 substances) |

The other 23 detected substances have no TDB data (`tdb_rows = 0`). That set is the answer pool for CQ4's "no treatability study". The manual aliases are marked `manual`; review them before treating them as gold.

### 3.3 Spatial links are incomplete

Of the 10,136 Maine sample points that have observations, only 4,435 (44%) link directly to a town (county subdivision) and an S2 cell. A pure-graph "in county X" or "downstream of facility Y" query therefore sees only 70% of observations. For the rest:

| How the point can be placed | Sample points | Observations |
|---|---:|---:|
| Direct town / S2 link in the graph | 4,435 | 587,562 |
| Borrow the EGAD site's town (`sites.csv`) | 3,751 | 172,147 |
| WKT coordinates only (needs point-in-polygon) | 1,064 | 48,777 |
| No town, no site town, no WKT | 886 | 27,112 |

`sample_points.csv` keeps `town`, `s2_cell`, `site` and `wkt` so the ETL can apply these fallbacks in order. The gold queries should state which level they use.

### 3.4 "Above the federal limit"

- The federal MCL for PFOS (and PFOA) is **4.0 ng/L**. It is still in force as of October 2026; EPA's May 2026 proposals keep it but would move compliance from 2029 to 2031.
- An exceedance is therefore not yet a violation. Word the CQ as "above the 4.0 ng/L MCL".
- Detected results come in 8 units: ng/L, ng/g, µg/kg, µg/L, mg/L and others. Convert µg/L ×1000 and mg/L ×10⁶ before comparing, and use only water samples.

## 4. Competency questions against the data

| CQ | Graphs needed | Answerable? | Notes |
|---|---|---|---|
| CQ1: water systems in a Maine county with PFOS above the limit | sawgraph + hydrologykg (PWS, county) + spatialkg (county labels) | ⚠️ Yes, but small | About 11 PWSIDs have PFOS results. Private-well framing gives thousands of rows. Include both PFOS DTXSIDs. |
| CQ2: treatment processes with removal data for PFOS | TDB | ✅ | 592 PFOS rows in `removal_data.csv` (contid 11020, `form_of_contaminant` = PFOS). |
| CQ3: processes effective for each system with a PFOS exceedance | CQ1 + TDB via crosswalk | ⚠️ Inherits CQ1's issue | Join on DTXSID → `tdb_form`. |
| CQ4: contaminants downstream of facilities in an industry with no treatability study | fiokg → S2 ← hydrologykg flow paths → downstream → S2 ← sawgraph + TDB | ✅ | Facility S2 cell → flow paths crossing it → downstream flow paths → their S2 cells → sample points there. Rows in the crosswalk with `tdb_rows = 0` are the "no treatability study" set. |

## 5. What was pulled

Run `python sawgraph_pull.py`. Each table is one SPARQL query limited to Maine, and IRIs are kept in full so rows join back to the live graphs.

| File (`sawgraph_dump/`) | Graph | Rows | What it is |
|---|---|---:|---|
| `observations.csv.gz` | sawgraph | 835,598 | Every Maine EGAD observation plus WQP observations at Maine points. `value` + `result` (`detect` / `non-detect` / `ambiguous`) are parsed from `values`, which is kept raw. |
| `samples.csv.gz` | sawgraph | 63,815 | Material type(s), ContaminOSO sample classes (e.g. `TreatedWaterSample`), sampled feature. |
| `sample_points.csv` | sawgraph | 10,395 | Feature type, EGAD site, town geoId, S2 cell, WKT. |
| `sites.csv` | sawgraph | 2,546 | EGAD sites; `pwsid` is filled for 117. |
| `substances.csv` | sawgraph | 101 | DSSTox substances: label, acronym, CAS numbers, chain length, PFAS classes. |
| `dataset_substances.csv` | sawgraph | 247 | EGAD parameters and WQP characteristics, with their DTXSID mapping. |
| `public_water_systems.csv` | hydrologykg | 6,402 | Maine PWS from SDWIS: name, county, population, source, CWS/NTNCWS/TNCWS, active or not. |
| `flowpaths.csv` | hydrologykg | 32,243 | NHDPlus V2 flow paths in HUC4 0101–0106, with direct downstream COMIDs. |
| `flowpath_s2.csv.gz` | hydrologykg | 101,349 | Flow path ↔ S2 cell crossings, for "downstream of" joins. |
| `facilities.csv` | fiokg | 12,271 | Maine FRS facilities: county, town, S2 cell, WKT, NAICS codes, EPA PFAS-facility flag. |
| `naics.csv` | fiokg | 2,125 | NAICS 2017/2022 codes with labels and parent codes. |
| `admin_regions.csv` | spatialkg | 563 | Maine state, 16 counties and 529 towns. States and counties appear under both their KWG and Data Commons IRIs. |
| `tdb_substance_crosswalk.csv` | built locally | 79 | DTXSID → TDB PFAS form, with Maine detection counts and match method (§3.2). |

Not pulled; query these live if a CQ needs them:

- the S2 cell neighbour graph (`spatialkg`)
- Maine Geological Survey wells (153,275, `hydrologykg`)
- lakes and waterbodies
- FRS records and enforcement history (`fiokg`)

Ontologies (`ontologies/`) come straight from the SAWGraph GitHub repositories. File names are `<repo>__<path>`.

## Sources

- OKN registry: [SAWGraph PFAS KG](https://registry.okn.us/registry/kgs/sawgraph/), [Spatial KG](https://registry.okn.us/registry/kgs/spatialkg/), [Hydrology KG](https://registry.okn.us/registry/kgs/hydrologykg/), [FRS KG](https://registry.okn.us/registry/kgs/fiokg/)
- Ontology repositories: [SAWGraph/contaminoso](https://github.com/SAWGraph/contaminoso), [SAWGraph/fio](https://github.com/SAWGraph/fio)
- PFOS MCL status (secondary sources; confirm in the Federal Register before fixing the threshold): [Ballard Spahr, June 2026](https://www.ballardspahr.com/insights/alerts-and-articles/2026/06/epa-rolls-back-pfas-regulations-states-fill-the-gap), [tapwatersafety.org](https://tapwatersafety.org/blog/epa-pfas-rule-explained/), [EPA 2024 rule overview](https://www.epa.gov/system/files/documents/2024-04/drinking-water-utilities-and-professionals-technical-overview-of-pfas-npdwr.pdf)
