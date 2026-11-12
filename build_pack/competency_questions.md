# Competency questions

The combined graph is SAWGraph's Maine data plus your extension and the TDB rows loaded with your mapping. It must be able to answer these six questions.

| ID | Question | Needs |
|---|---|---|
| S1 | Which private drinking-water wells in Cumberland County had a PFOS result above the federal limit? | SAWGraph |
| T1 | Which treatment processes have reported removal results for PFOS? | TDB |
| T2 | What is the highest percent removal reported for PFOA by ion exchange at full scale, and which study reported it? | TDB |
| T3 | Which PFAS have full-scale granular activated carbon studies on groundwater? | TDB |
| B1 | For private drinking-water wells in Cumberland County with a PFOS result above the federal limit, which treatment processes have a full-scale study reporting at least 90% PFOS removal? | Both |
| B2 | Which PFAS detected in Maine groundwater samples have no treatability study in the TDB? | Both |

S1 uses only SAWGraph data that already exists. It is listed so the set covers the whole graph.

## Definitions

**SAWGraph side** (see `sawgraph_example.ttl` for how these look in the data):

- **Federal limit:** EPA's maximum contaminant level for PFOS, 4.0 ng/L. Results carry their unit in `coso:measurementUnit`. Most are `unit:NanoGM-PER-L`.
- **Private drinking-water well:** a sample point whose feature type is `me_egad:featureType.PWSW` ("PRIVATE WATER SUPPLY WELL").
- **In Cumberland County:** the sample point is `kwg-ont:sfWithin` a town whose Data Commons geoId starts with `23005`. 23 is Maine's FIPS code and 005 is Cumberland County's.
- **Maine groundwater sample:** a sample with `coso:sampleOfMaterialType me_egad:sampleMaterialType.GW`.
- **Detected:** the result's `coso:measurementValue` is a number. The other values are the strings "non-detect" and "non-quantified".
- **PFOS / PFOA in SAWGraph:** the substances `dsstox:DTXSID3031864` and `dsstox:DTXSID8031865`, linked from observations by `coso:ofDSSToxSubstance`.

**TDB side** (see `tdb_schema.md`):

- **Reported removal result:** a TDB row for that compound and process with a non-empty `removal_raw`.
- **Full scale:** `scale` is "Full".
- **Groundwater (TDB):** `water` is "Ground Water".
- **At least 90% removal:** `removal_value` is 90 or more and `removal_type` is "Percent Removal". A `>` in `removal_qualifier` means the true value is higher than `removal_value`.
- **Study:** a TDB reference, identified by `reference_number`, with `author` and `year`.
- **Treatability study for a SAWGraph substance:** any TDB row whose `form_of_contaminant` corresponds to that substance in `substance_crosswalk.csv`.
