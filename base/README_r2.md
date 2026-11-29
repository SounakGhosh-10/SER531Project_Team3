# Round 2 base graph: SAWGraph Maine PFAS data plus facilities, industries, streams and counties

`maine_base_r2.nt.gz` is the SAWGraph side of the combined graph for the twelve round 2 questions. It contains every triple of the round 1 file `maine_base.nt.gz` (see `README.md`) plus the triples that S3 and B3 need. It is built by `base/build_base_r2.py` (Slurm job `base/build_base_r2.sbatch`). The added triples come straight from the public endpoints in SAWGraph's own vocabulary. They are **not** reconstructed from the CSVs in `sawgraph_dump/`, which are used only for the checks below. The round 1 file is read and left as it is.

| | |
|---|---|
| Sources | `https://apps.okn.us/<graph>/sparql` (QLever), graphs `fiokg`, `hydrologykg`, `sawgraph`, `spatialkg` |
| Pulled | 2026-11-29 06:06:18 MST (Slurm job 2682759) |
| Path on Sol | `/scratch/sghos104/SER531Project/SER531Project_Team3/base/maine_base_r2.nt.gz` |
| Size | 53,783,283 bytes (gzip), 10,544,900 distinct triples |
| sha256 | `5a5f560479d8fb67557bba1312ea114fa980842fd7d16936e276bdbc9d781fcc` |
| Round 1 file inside it | `maine_base.nt.gz`, 10,063,579 triples, sha256 `3ca77a1392e2ea166f0afbeb12e08041cfef777fc74be59f48c5079639505224` (as recorded in `README.md`: yes) |
| Added triples | 481,321 (481,321 after merging duplicates with round 1) |
| In git | No. The file is listed in `.gitignore`; rebuild it with the command below. |

```
sbatch base/build_base_r2.sbatch        # or: python base/build_base_r2.py --resume
```

The file is N-Triples, de-duplicated and sorted, written with a fixed gzip header, so the sha256 only changes when the endpoints' data changes.

## What was added

| What | Graph | Scope (from `sawgraph_pull.py`) |
|---|---|---|
| Maine facilities | `fiokg` | `frs:FRS-Facility` that is `kwg:sfWithin` a Maine county (`kwgr:administrativeRegion.USA.23xxx`) |
| Industry codes | `fiokg` | every `fio:Industry` with a `dcterms:identifier` |
| Maine flow paths | `hydrologykg` | `hyf:HY_FlowPath` whose `nhd:hasReachCode` starts with a HUC4 code that drains Maine (0101, 0102, 0103, 0104, 0105, 0106) |
| Sample points | `sawgraph` | the round 1 sample points (EGAD, and WQP points in a Maine town) |
| Counties | `spatialkg` | level 2 regions (`kwg:AdministrativeRegion_2`) whose `kwg:hasFIPS` starts with 23 |

## Added triples per predicate

Counts are distinct triples per row, before merging with round 1.

| Node | Predicate | Kept objects | Triples |
|---|---|---|---:|
| Facilities | `rdf:type` | `frs:FRS-Facility` and `frs:EPA-PFAS-Facility` only | 12,636 |
| Facilities | `rdfs:label` | all | 12,271 |
| Facilities | `fio:ofIndustry` | all | 17,683 |
| Facilities | `kwg:sfWithin` | Maine county nodes | 12,271 |
| Facilities | `kwg:sfWithin` | S2 level-13 cells | 9,834 |
| Industry codes | `rdf:type` | every IRI type | 12,750 |
| Industry codes | `rdfs:label` | all | 2,125 |
| Industry codes | `dcterms:identifier` | all | 2,125 |
| Industry codes | `fio:subcodeOf` | all | 6,304 |
| Flow paths | `rdf:type` | every IRI type | 225,701 |
| Flow paths | `hyf:downstreamFlowPath` | all | 64,247 |
| Flow paths | `kwg:sfCrosses` | S2 level-13 cells | 98,809 |
| Sample points | `kwg:sfWithin` | S2 level-13 cells | 4,533 |
| Counties | `rdfs:label` | all | 32 |
| **All added** | | | **481,321** |

Notes:

- Round 1 kept only the town link of a sample point. The S2 cell link added here is what B3 uses to place a sample point on a stream.
- `hyf:downstreamFlowPath` holds the direct edges. `hyf:downstreamFlowPathTC` (the closure, hundreds of millions of triples) is not pulled. A question that needs "downstream, any number of steps" follows `hyf:downstreamFlowPath` repeatedly (`hyf:downstreamFlowPath*` in SPARQL).
- At the endpoint every flow path is also `hyf:downstreamFlowPath` of itself. These self edges are part of SAWGraph's data and are kept.
- A flow path's `kwg:sfCrosses` also points at other flow paths. Only the S2 cell objects are kept.
- Facilities also carry `kwg:sfWithin` a Data Commons town. That link is not pulled: S3 defines "in Kennebec County" for a facility by the county node.
- S2 cell nodes have no triples of their own in this file. They occur only as objects.

## Check against `sawgraph_dump/`

| What | Base graph | `sawgraph_dump/` | Match | Note |
|---|---:|---:|---|---|
| Maine facilities (subjects typed frs:FRS-Facility) | 12,271 | 12,271 | yes |  |
| Facilities flagged frs:EPA-PFAS-Facility | 365 | 365 | yes |  |
| Facilities with an rdfs:label | 12,271 | 12,271 | yes |  |
| Facility and industry pairs (fio:ofIndustry) | 17,683 | 17,683 | yes | same pairs |
| Facility and county pairs | 12,271 | 12,271 | yes | the CSV keeps one county per facility; same pairs |
| Facility and S2 level-13 cell pairs | 9,834 | 9,834 | yes | same pairs |
| EPA PFAS facilities in Kennebec County (S3) | 21 | 21 | yes |  |
| ... of these, with at least one fio:ofIndustry | 17 | 17 | yes |  |
| Industry codes (subjects with a dcterms:identifier) | 2,125 | 2,125 | yes |  |
| Industry codes with an rdfs:label | 2,125 | 2,125 | yes |  |
| fio:subcodeOf pairs | 6,304 | 6,304 | yes | same pairs |
| Industry IRIs linked from Maine facilities that are outside the industry-code scope (no dcterms:identifier at the endpoint) | 165 |  |  | they appear only as objects of fio:ofIndustry, with no label, identifier or fio:subcodeOf; 2066 facilities link to at least one |
| Maine flow paths (subjects with an rdf:type) | 32,243 | 32,243 | yes |  |
| hyf:downstreamFlowPath edges to another flow path | 32,004 | 32,004 | yes | same pairs; the endpoint also has 32243 edges from a flow path to itself, which the CSV query filtered out and the base graph keeps |
| Flow path and S2 level-13 cell pairs (kwg:sfCrosses) | 98,809 | 98,809 | yes | same pairs; flowpath_s2.csv.gz has 101349 rows in all, and the other 2540 are crossings of one flow path with another flow path, not with a cell (not pulled) |
| Sample point and S2 level-13 cell pairs | 4,533 | 4,533 | yes | same pairs as the s2_cell column |
| Maine county nodes with an rdfs:label (level 2 regions) | 32 | 32 | yes | same nodes; 16 KnowWhereGraph county nodes and 16 Data Commons county nodes |

## Queries

Every query is a `CONSTRUCT` with one output triple pattern and no `OPTIONAL`, sent with `Accept: application/n-triples` and `Accept-Encoding: gzip`. All share these prefixes:

```sparql
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX coso: <http://w3id.org/coso/v1/contaminoso#>
PREFIX egad: <http://w3id.org/sawgraph/v1/me-egad#>
PREFIX wqp: <http://w3id.org/sawgraph/v1/us-wqp#>
PREFIX frs: <http://w3id.org/fio/v1/epa-frs#>
PREFIX fio: <http://w3id.org/fio/v1/fio#>
PREFIX nhd: <http://nhdplusv2.spatialai.org/v1/nhdplusv2#>
PREFIX hyf: <https://www.opengis.net/def/schema/hy_features/hyf/>
PREFIX kwg: <http://stko-kwg.geog.ucsb.edu/lod/ontology/>
```

| Query | Graph | Triples | SPARQL (after the prefixes) |
|---|---|---:|---|
| `facility.rdf_type.maine` | `fiokg` | 12,636 | `CONSTRUCT { ?n rdf:type ?x } WHERE { ?n a frs:FRS-Facility ; kwg:sfWithin ?cty . FILTER(STRSTARTS(STR(?cty), "http://stko-kwg.geog.ucsb.edu/lod/resource/administrativeRegion.USA.23") && STRLEN(STR(?cty)) = 73) ?n rdf:type ?x . FILTER(?x = frs:FRS-Facility \|\| ?x = frs:EPA-PFAS-Facility) }` |
| `facility.rdfs_label.maine` | `fiokg` | 12,271 | `CONSTRUCT { ?n rdfs:label ?x } WHERE { ?n a frs:FRS-Facility ; kwg:sfWithin ?cty . FILTER(STRSTARTS(STR(?cty), "http://stko-kwg.geog.ucsb.edu/lod/resource/administrativeRegion.USA.23") && STRLEN(STR(?cty)) = 73) ?n rdfs:label ?x .  }` |
| `facility.fio_ofIndustry.maine` | `fiokg` | 17,683 | `CONSTRUCT { ?n fio:ofIndustry ?x } WHERE { ?n a frs:FRS-Facility ; kwg:sfWithin ?cty . FILTER(STRSTARTS(STR(?cty), "http://stko-kwg.geog.ucsb.edu/lod/resource/administrativeRegion.USA.23") && STRLEN(STR(?cty)) = 73) ?n fio:ofIndustry ?x .  }` |
| `facility.kwg_sfWithin_county.maine` | `fiokg` | 12,271 | `CONSTRUCT { ?n kwg:sfWithin ?x } WHERE { ?n a frs:FRS-Facility ; kwg:sfWithin ?cty . FILTER(STRSTARTS(STR(?cty), "http://stko-kwg.geog.ucsb.edu/lod/resource/administrativeRegion.USA.23") && STRLEN(STR(?cty)) = 73) ?n kwg:sfWithin ?x . FILTER(STRSTARTS(STR(?x), "http://stko-kwg.geog.ucsb.edu/lod/resource/administrativeRegion.USA.23") && STRLEN(STR(?x)) = 73) }` |
| `facility.kwg_sfWithin_s2.maine` | `fiokg` | 9,834 | `CONSTRUCT { ?n kwg:sfWithin ?x } WHERE { ?n a frs:FRS-Facility ; kwg:sfWithin ?cty . FILTER(STRSTARTS(STR(?cty), "http://stko-kwg.geog.ucsb.edu/lod/resource/administrativeRegion.USA.23") && STRLEN(STR(?cty)) = 73) ?n kwg:sfWithin ?x . FILTER(CONTAINS(STR(?x), "s2.level13")) }` |
| `industry.rdf_type.all` | `fiokg` | 12,750 | `CONSTRUCT { ?n rdf:type ?x } WHERE { ?n a fio:Industry ; dcterms:identifier ?c . ?n rdf:type ?x . FILTER(isIRI(?x)) }` |
| `industry.rdfs_label.all` | `fiokg` | 2,125 | `CONSTRUCT { ?n rdfs:label ?x } WHERE { ?n a fio:Industry ; dcterms:identifier ?c . ?n rdfs:label ?x .  }` |
| `industry.dcterms_identifier.all` | `fiokg` | 2,125 | `CONSTRUCT { ?n dcterms:identifier ?x } WHERE { ?n a fio:Industry ; dcterms:identifier ?c . ?n dcterms:identifier ?x .  }` |
| `industry.fio_subcodeOf.all` | `fiokg` | 6,304 | `CONSTRUCT { ?n fio:subcodeOf ?x } WHERE { ?n a fio:Industry ; dcterms:identifier ?c . ?n fio:subcodeOf ?x .  }` |
| `flowpath.rdf_type.huc0101` | `hydrologykg` | 40,838 | `CONSTRUCT { ?n rdf:type ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0101")) ?n rdf:type ?x . FILTER(isIRI(?x)) }` |
| `flowpath.rdf_type.huc0102` | `hydrologykg` | 57,834 | `CONSTRUCT { ?n rdf:type ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0102")) ?n rdf:type ?x . FILTER(isIRI(?x)) }` |
| `flowpath.rdf_type.huc0103` | `hydrologykg` | 29,974 | `CONSTRUCT { ?n rdf:type ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0103")) ?n rdf:type ?x . FILTER(isIRI(?x)) }` |
| `flowpath.rdf_type.huc0104` | `hydrologykg` | 12,432 | `CONSTRUCT { ?n rdf:type ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0104")) ?n rdf:type ?x . FILTER(isIRI(?x)) }` |
| `flowpath.rdf_type.huc0105` | `hydrologykg` | 42,371 | `CONSTRUCT { ?n rdf:type ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0105")) ?n rdf:type ?x . FILTER(isIRI(?x)) }` |
| `flowpath.rdf_type.huc0106` | `hydrologykg` | 42,252 | `CONSTRUCT { ?n rdf:type ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0106")) ?n rdf:type ?x . FILTER(isIRI(?x)) }` |
| `flowpath.hyf_downstreamFlowPath.huc0101` | `hydrologykg` | 11,698 | `CONSTRUCT { ?n hyf:downstreamFlowPath ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0101")) ?n hyf:downstreamFlowPath ?x .  }` |
| `flowpath.hyf_downstreamFlowPath.huc0102` | `hydrologykg` | 16,584 | `CONSTRUCT { ?n hyf:downstreamFlowPath ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0102")) ?n hyf:downstreamFlowPath ?x .  }` |
| `flowpath.hyf_downstreamFlowPath.huc0103` | `hydrologykg` | 8,580 | `CONSTRUCT { ?n hyf:downstreamFlowPath ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0103")) ?n hyf:downstreamFlowPath ?x .  }` |
| `flowpath.hyf_downstreamFlowPath.huc0104` | `hydrologykg` | 3,573 | `CONSTRUCT { ?n hyf:downstreamFlowPath ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0104")) ?n hyf:downstreamFlowPath ?x .  }` |
| `flowpath.hyf_downstreamFlowPath.huc0105` | `hydrologykg` | 11,773 | `CONSTRUCT { ?n hyf:downstreamFlowPath ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0105")) ?n hyf:downstreamFlowPath ?x .  }` |
| `flowpath.hyf_downstreamFlowPath.huc0106` | `hydrologykg` | 12,039 | `CONSTRUCT { ?n hyf:downstreamFlowPath ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0106")) ?n hyf:downstreamFlowPath ?x .  }` |
| `flowpath.kwg_sfCrosses_s2.huc0101` | `hydrologykg` | 19,161 | `CONSTRUCT { ?n kwg:sfCrosses ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0101")) ?n kwg:sfCrosses ?x . FILTER(CONTAINS(STR(?x), "s2.level13")) }` |
| `flowpath.kwg_sfCrosses_s2.huc0102` | `hydrologykg` | 24,916 | `CONSTRUCT { ?n kwg:sfCrosses ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0102")) ?n kwg:sfCrosses ?x . FILTER(CONTAINS(STR(?x), "s2.level13")) }` |
| `flowpath.kwg_sfCrosses_s2.huc0103` | `hydrologykg` | 14,126 | `CONSTRUCT { ?n kwg:sfCrosses ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0103")) ?n kwg:sfCrosses ?x . FILTER(CONTAINS(STR(?x), "s2.level13")) }` |
| `flowpath.kwg_sfCrosses_s2.huc0104` | `hydrologykg` | 6,446 | `CONSTRUCT { ?n kwg:sfCrosses ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0104")) ?n kwg:sfCrosses ?x . FILTER(CONTAINS(STR(?x), "s2.level13")) }` |
| `flowpath.kwg_sfCrosses_s2.huc0105` | `hydrologykg` | 17,675 | `CONSTRUCT { ?n kwg:sfCrosses ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0105")) ?n kwg:sfCrosses ?x . FILTER(CONTAINS(STR(?x), "s2.level13")) }` |
| `flowpath.kwg_sfCrosses_s2.huc0106` | `hydrologykg` | 16,485 | `CONSTRUCT { ?n kwg:sfCrosses ?x } WHERE { ?n a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(STRSTARTS(STR(?rc), "0106")) ?n kwg:sfCrosses ?x . FILTER(CONTAINS(STR(?x), "s2.level13")) }` |
| `sample_point.kwg_sfWithin_s2.egad` | `sawgraph` | 4,469 | `CONSTRUCT { ?n kwg:sfWithin ?x } WHERE { ?n a egad:EGAD-SamplePoint . ?n kwg:sfWithin ?x . FILTER(CONTAINS(STR(?x), "s2.level13")) }` |
| `sample_point.kwg_sfWithin_s2.wqp` | `sawgraph` | 64 | `CONSTRUCT { ?n kwg:sfWithin ?x } WHERE { ?wo a wqp:Observation ; coso:observedAtSamplePoint ?n . ?n kwg:sfWithin ?mt . FILTER(STRSTARTS(STR(?mt), "https://datacommons.org/browser/geoId/23")) ?n kwg:sfWithin ?x . FILTER(CONTAINS(STR(?x), "s2.level13")) }` |
| `county.rdfs_label.maine` | `spatialkg` | 32 | `CONSTRUCT { ?n rdfs:label ?x } WHERE { ?n kwg:hasFIPS ?f . FILTER(STRSTARTS(STR(?f), "23")) ?n a kwg:AdministrativeRegion_2 . ?n rdfs:label ?x .  }` |

The per-query results are kept in `base/parts_r2/` (not in git), and `base/base_r2_summary.json` holds these tables in machine-readable form.
