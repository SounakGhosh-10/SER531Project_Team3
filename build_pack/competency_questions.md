# Competency questions

The combined graph is SAWGraph's Maine data plus your extension and the TDB rows loaded with your mapping. It must be able to answer these twelve questions.

This is the round 2 list (29 November 2026). The first round used six of these: S1, T1, T2, T3, B1 and B2. Their wording and definitions are unchanged, and the round 1 file is kept as `competency_questions_round1.md`. The six added questions are S2, S3, T4, B3, B4 and B5.

| ID | Question | Needs | Round |
|---|---|---|---|
| S1 | Which private drinking-water wells in Cumberland County had a PFOS result above the federal limit? | SAWGraph | 1 |
| S2 | How many distinct PFAS were detected in groundwater samples in Kennebec County? | SAWGraph | 2 |
| S3 | Which facilities that EPA flags as PFAS-related are in Kennebec County, and what industry is each in? | SAWGraph | 2 |
| T1 | Which treatment processes have reported removal results for PFOS? | TDB | 1 |
| T2 | What is the highest percent removal reported for PFOA by ion exchange at full scale, and which study reported it? | TDB | 1 |
| T3 | Which PFAS have full-scale granular activated carbon studies on groundwater? | TDB | 1 |
| T4 | Which treatment processes have only bench-scale evidence for GenX? | TDB | 2 |
| B1 | For private drinking-water wells in Cumberland County with a PFOS result above the federal limit, which treatment processes have a full-scale study reporting at least 90% PFOS removal? | Both | 1 |
| B2 | Which PFAS detected in Maine groundwater samples have no treatability study in the TDB? | Both | 1 |
| B3 | Which PFAS detected in surface water downstream of a paper manufacturing facility have no full-scale treatability study in the TDB? | Both | 2 |
| B4 | For the five PFAS detected most often in Maine private drinking-water wells, what is the median percent removal reported for full-scale granular activated carbon? | Both | 2 |
| B5 | For the private drinking-water well with the most distinct PFAS detected, which treatment processes have a full-scale study reporting at least 90% removal for each of those PFAS? | Both | 2 |

S1, S2 and S3 use only SAWGraph data that already exists. They are listed so the set covers the whole graph. S3 and B3 also use SAWGraph's facility and stream data, which already exists and is modelled by SAWGraph's own ontologies. Your extension does not need to model facilities, industries or streams.

## Definitions

Prefixes that `sawgraph_example.ttl` does not declare: `kwgr:` is `http://stko-kwg.geog.ucsb.edu/lod/resource/`, `frs:` is `http://w3id.org/fio/v1/epa-frs#`, `fio:` is `http://w3id.org/fio/v1/fio#` and `hyf:` is `https://www.opengis.net/def/schema/hy_features/hyf/`.

**SAWGraph side** (see `sawgraph_example.ttl` for how these look in the data):

- **Federal limit:** EPA's maximum contaminant level for PFOS, 4.0 ng/L. Results carry their unit in `coso:measurementUnit`. Most are `unit:NanoGM-PER-L`.
- **Private drinking-water well:** a sample point whose feature type is `me_egad:featureType.PWSW` ("PRIVATE WATER SUPPLY WELL").
- **In Cumberland County / in Kennebec County:** the sample point is `kwg-ont:sfWithin` a town whose Data Commons geoId starts with `23005` (Cumberland) or `23011` (Kennebec). 23 is Maine's FIPS code, and 005 and 011 are the county codes.
- **Maine groundwater sample:** a sample with `coso:sampleOfMaterialType me_egad:sampleMaterialType.GW`.
- **Surface water sample:** a sample with `coso:sampleOfMaterialType me_egad:sampleMaterialType.SW`.
- **Detected:** the result's `coso:measurementValue` is a number. The other values are the strings "non-detect" and "non-quantified".
- **Distinct PFAS:** distinct substances linked from observations by `coso:ofDSSToxSubstance`. Observations with no such link are not counted.
- **PFOS / PFOA in SAWGraph:** the substances `dsstox:DTXSID3031864` and `dsstox:DTXSID8031865`, linked from observations by `coso:ofDSSToxSubstance`.
- **Detected most often (B4):** the five substances with the most detected results at private drinking-water wells in Maine.
- **Well with the most distinct PFAS (B5):** the private drinking-water well with the largest number of distinct detected substances. If several wells tie, the answer covers each of them.
- **Facility that EPA flags as PFAS-related (S3):** a facility of type `frs:EPA-PFAS-Facility` (namespace `http://w3id.org/fio/v1/epa-frs#`). It is in Kennebec County when it is `kwg-ont:sfWithin` the county `kwgr:administrativeRegion.USA.23011`.
- **Industry of a facility (S3, B3):** the industry linked by `fio:ofIndustry` (namespace `http://w3id.org/fio/v1/fio#`), an industry code under `http://w3id.org/fio/v1/naics#`. Its label is its `rdfs:label`.
- **Paper manufacturing facility (B3):** a facility whose industry is NAICS code 322 or a code below it (`fio:subcodeOf`, followed upwards).
- **Downstream of a facility (B3):** the facility lies in an S2 cell (`kwg-ont:sfWithin` a level-13 cell). A stream flow path crosses that cell (`kwg-ont:sfCrosses`). The sample point lies in a cell crossed by that flow path or by any flow path downstream of it (`hyf:downstreamFlowPath`, followed any number of times).

**TDB side** (see `tdb_schema.md`):

- **Reported removal result:** a TDB row for that compound and process with a non-empty `removal_raw`.
- **Full scale:** `scale` is "Full".
- **Only bench-scale evidence (T4):** the process has at least one reported removal result for the compound, and every such row has `scale` "Bench".
- **GenX (T4):** `form_of_contaminant` is "GenX".
- **Groundwater (TDB):** `water` is "Ground Water".
- **At least 90% removal:** `removal_value` is 90 or more and `removal_type` is "Percent Removal". A `>` in `removal_qualifier` means the true value is higher than `removal_value`.
- **Median percent removal (B4):** the median of `removal_value` over the rows for that compound with process "Granular Activated Carbon", `scale` "Full" and `removal_type` "Percent Removal". Rows with no `removal_value` are left out.
- **Study:** a TDB reference, identified by `reference_number`, with `author` and `year`.
- **Treatability study for a SAWGraph substance:** any TDB row whose `form_of_contaminant` corresponds to that substance in `substance_crosswalk.csv`.
- **No full-scale treatability study (B3):** the substance has no such row with `scale` "Full". A substance with no TDB rows at all also counts.
