# Shared base graph: SAWGraph Maine PFAS data

`maine_base.nt.gz` is the SAWGraph side of the combined graph, identical for every builder. It is built once, by `base/build_base.py` (Slurm job `base/build_base.sbatch`), straight from the public endpoint in SAWGraph's own vocabulary. It is **not** reconstructed from the CSVs in `sawgraph_dump/`.

| | |
|---|---|
| Source | `https://apps.okn.us/sawgraph/sparql` (QLever) |
| Pulled | 2026-11-12 03:49:44 MST (Slurm job 1171485) |
| Path on Sol | `/scratch/sghos104/SER531Project/SER531Project_Team3/base/maine_base.nt.gz` |
| Size | 51,170,177 bytes (gzip), 10,063,579 distinct triples |
| sha256 | `3ca77a1392e2ea166f0afbeb12e08041cfef777fc74be59f48c5079639505224` |
| In git | No. The file is listed in `.gitignore`; rebuild it with the command below. |

```
sbatch base/build_base.sbatch        # or: python base/build_base.py --resume
```

The file is N-Triples, de-duplicated and sorted, written with a fixed gzip header, so the sha256 only changes when the endpoint's data changes.

## Scope

The same as `sawgraph_dump/`, using the scoping patterns of `sawgraph_pull.py`:

- **EGAD:** every `egad:EGAD-PFAS-Observation`, `egad:EGAD-Sample` and `egad:EGAD-SamplePoint` (all of EGAD is Maine).
- **WQP:** `wqp:Observation`s at a sample point that is `kwg:sfWithin` a town whose Data Commons geoId starts with `23`, plus their samples and sample points.
- **Substances:** every `coso:Substance` whose IRI starts with `http://w3id.org/DSSTox/v1/DTXSID`.

## Content and triple counts per predicate

Only what the six competency questions need. Counts are distinct triples per query, before merging.

| Node | Predicate | EGAD | WQP | Total |
|---|---|---:|---:|---:|
| Observations | `rdf:type` | 4,166,005 | 11,985 | 4,177,990 |
| Observations | `coso:ofDSSToxSubstance` | 778,239 | 2,367 | 780,606 |
| Observations | `coso:analyzedSample` | 833,201 | 2,397 | 835,598 |
| Observations | `coso:observedAtSamplePoint` | 833,201 | 2,397 | 835,598 |
| Observations | `coso:hasResult` | 833,201 | 2,397 | 835,598 |
| Results | `coso:measurementValue` | 1,474,041 | 4,555 | 1,478,596 |
| Results | `coso:measurementUnit` | 192,478 | 239 | 192,717 |
| Samples | `rdf:type` | 697,262 | 710 | 697,972 |
| Samples | `coso:sampleOfMaterialType` | 66,298 | 142 | 66,440 |
| Samples | `coso:fromSamplePoint` | 63,744 | 71 | 63,815 |
| Sample points | `rdf:type` | 72,317 | 448 | 72,765 |
| Sample points | `coso:ofFeatureType` | 10,331 | 0 | 10,331 |
| Sample points | `kwg:sfWithin` | 4,458 | 64 | 4,522 |
| Sample points | `rdfs:label` | 10,331 | 64 | 10,395 |
| Substances | `rdf:type` | | | 502 |
| Substances | `rdfs:label` | | | 69 |
| Substances | `skos:altLabel` | | | 25 |
| Substances | `dsstox:hasCASRN` | | | 40 |
| **All queries** | | | | **10,063,579** |
| **File (after merging duplicates)** | | | | **10,063,579** |

Notes:

- `rdf:type` keeps every IRI type the endpoint serves (it stores inferred super-class types). Blank-node types (OWL restrictions) are left out.
- `kwg:sfWithin` keeps only Data Commons town geoIds (`https://datacommons.org/browser/geoId/…`). S2 cells are left out. "In Cumberland County" is the geoId prefix `23005`, so no county triples are needed.
- `coso:measurementValue` has more triples than there are results because non-detects carry two values (`"non-detect"` and `"non-quantified"`). `coso:measurementUnit` exists only for results with a number.
- No WQP sample point in scope has a `coso:ofFeatureType`.

## Check against `sawgraph_dump/`

| | Base graph (distinct subjects with an `rdf:type`) | `sawgraph_dump/` |
|---|---:|---:|
| Observations | 835,598 | 835,598 |
| Samples | 63,815 | 63,815 |
| Sample points | 10,395 | 10,395 |
| Substances | 101 | 101 |

All four counts match.

## Queries

Every query is a `CONSTRUCT` with one output triple pattern and no `OPTIONAL` (QLever fails on `CONSTRUCT` with `OPTIONAL` blocks with "Tried to allocate … MB"). They are split by predicate and by source, sent with `Accept: application/n-triples` and `Accept-Encoding: gzip`. All share these prefixes:

```sparql
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX coso: <http://w3id.org/coso/v1/contaminoso#>
PREFIX egad: <http://w3id.org/sawgraph/v1/me-egad#>
PREFIX wqp: <http://w3id.org/sawgraph/v1/us-wqp#>
PREFIX dsstox: <http://w3id.org/DSSTox/v1/>
PREFIX kwg: <http://stko-kwg.geog.ucsb.edu/lod/ontology/>
```

| Query | Triples | SPARQL (after the prefixes) |
|---|---:|---|
| `observation.rdf_type.egad` | 4,166,005 | `CONSTRUCT { ?n rdf:type ?x } WHERE { ?n a egad:EGAD-PFAS-Observation . ?n rdf:type ?x . FILTER(isIRI(?x)) }` |
| `observation.rdf_type.wqp` | 11,985 | `CONSTRUCT { ?n rdf:type ?x } WHERE { ?n a wqp:Observation ; coso:observedAtSamplePoint ?mp . ?mp kwg:sfWithin ?mt . FILTER(STRSTARTS(STR(?mt), "https://datacommons.org/browser/geoId/23")) ?n rdf:type ?x . FILTER(isIRI(?x)) }` |
| `observation.coso_ofDSSToxSubstance.egad` | 778,239 | `CONSTRUCT { ?n coso:ofDSSToxSubstance ?x } WHERE { ?n a egad:EGAD-PFAS-Observation . ?n coso:ofDSSToxSubstance ?x .  }` |
| `observation.coso_ofDSSToxSubstance.wqp` | 2,367 | `CONSTRUCT { ?n coso:ofDSSToxSubstance ?x } WHERE { ?n a wqp:Observation ; coso:observedAtSamplePoint ?mp . ?mp kwg:sfWithin ?mt . FILTER(STRSTARTS(STR(?mt), "https://datacommons.org/browser/geoId/23")) ?n coso:ofDSSToxSubstance ?x .  }` |
| `observation.coso_analyzedSample.egad` | 833,201 | `CONSTRUCT { ?n coso:analyzedSample ?x } WHERE { ?n a egad:EGAD-PFAS-Observation . ?n coso:analyzedSample ?x .  }` |
| `observation.coso_analyzedSample.wqp` | 2,397 | `CONSTRUCT { ?n coso:analyzedSample ?x } WHERE { ?n a wqp:Observation ; coso:observedAtSamplePoint ?mp . ?mp kwg:sfWithin ?mt . FILTER(STRSTARTS(STR(?mt), "https://datacommons.org/browser/geoId/23")) ?n coso:analyzedSample ?x .  }` |
| `observation.coso_observedAtSamplePoint.egad` | 833,201 | `CONSTRUCT { ?n coso:observedAtSamplePoint ?x } WHERE { ?n a egad:EGAD-PFAS-Observation . ?n coso:observedAtSamplePoint ?x .  }` |
| `observation.coso_observedAtSamplePoint.wqp` | 2,397 | `CONSTRUCT { ?n coso:observedAtSamplePoint ?x } WHERE { ?n a wqp:Observation ; coso:observedAtSamplePoint ?mp . ?mp kwg:sfWithin ?mt . FILTER(STRSTARTS(STR(?mt), "https://datacommons.org/browser/geoId/23")) ?n coso:observedAtSamplePoint ?x .  }` |
| `observation.coso_hasResult.egad` | 833,201 | `CONSTRUCT { ?n coso:hasResult ?x } WHERE { ?n a egad:EGAD-PFAS-Observation . ?n coso:hasResult ?x .  }` |
| `observation.coso_hasResult.wqp` | 2,397 | `CONSTRUCT { ?n coso:hasResult ?x } WHERE { ?n a wqp:Observation ; coso:observedAtSamplePoint ?mp . ?mp kwg:sfWithin ?mt . FILTER(STRSTARTS(STR(?mt), "https://datacommons.org/browser/geoId/23")) ?n coso:hasResult ?x .  }` |
| `result.coso_measurementValue.egad` | 1,474,041 | `CONSTRUCT { ?n coso:measurementValue ?x } WHERE { ?ob a egad:EGAD-PFAS-Observation ; coso:hasResult ?n . ?n coso:measurementValue ?x .  }` |
| `result.coso_measurementValue.wqp` | 4,555 | `CONSTRUCT { ?n coso:measurementValue ?x } WHERE { ?wo a wqp:Observation ; coso:observedAtSamplePoint ?mp . ?mp kwg:sfWithin ?mt . FILTER(STRSTARTS(STR(?mt), "https://datacommons.org/browser/geoId/23")) ?wo coso:hasResult ?n . ?n coso:measurementValue ?x .  }` |
| `result.coso_measurementUnit.egad` | 192,478 | `CONSTRUCT { ?n coso:measurementUnit ?x } WHERE { ?ob a egad:EGAD-PFAS-Observation ; coso:hasResult ?n . ?n coso:measurementUnit ?x .  }` |
| `result.coso_measurementUnit.wqp` | 239 | `CONSTRUCT { ?n coso:measurementUnit ?x } WHERE { ?wo a wqp:Observation ; coso:observedAtSamplePoint ?mp . ?mp kwg:sfWithin ?mt . FILTER(STRSTARTS(STR(?mt), "https://datacommons.org/browser/geoId/23")) ?wo coso:hasResult ?n . ?n coso:measurementUnit ?x .  }` |
| `sample.rdf_type.egad` | 697,262 | `CONSTRUCT { ?n rdf:type ?x } WHERE { ?n a egad:EGAD-Sample . ?n rdf:type ?x . FILTER(isIRI(?x)) }` |
| `sample.rdf_type.wqp` | 710 | `CONSTRUCT { ?n rdf:type ?x } WHERE { ?wo a wqp:Observation ; coso:observedAtSamplePoint ?mp . ?mp kwg:sfWithin ?mt . FILTER(STRSTARTS(STR(?mt), "https://datacommons.org/browser/geoId/23")) ?wo coso:analyzedSample ?n . ?n rdf:type ?x . FILTER(isIRI(?x)) }` |
| `sample.coso_sampleOfMaterialType.egad` | 66,298 | `CONSTRUCT { ?n coso:sampleOfMaterialType ?x } WHERE { ?n a egad:EGAD-Sample . ?n coso:sampleOfMaterialType ?x .  }` |
| `sample.coso_sampleOfMaterialType.wqp` | 142 | `CONSTRUCT { ?n coso:sampleOfMaterialType ?x } WHERE { ?wo a wqp:Observation ; coso:observedAtSamplePoint ?mp . ?mp kwg:sfWithin ?mt . FILTER(STRSTARTS(STR(?mt), "https://datacommons.org/browser/geoId/23")) ?wo coso:analyzedSample ?n . ?n coso:sampleOfMaterialType ?x .  }` |
| `sample.coso_fromSamplePoint.egad` | 63,744 | `CONSTRUCT { ?n coso:fromSamplePoint ?x } WHERE { ?n a egad:EGAD-Sample . ?n coso:fromSamplePoint ?x .  }` |
| `sample.coso_fromSamplePoint.wqp` | 71 | `CONSTRUCT { ?n coso:fromSamplePoint ?x } WHERE { ?wo a wqp:Observation ; coso:observedAtSamplePoint ?mp . ?mp kwg:sfWithin ?mt . FILTER(STRSTARTS(STR(?mt), "https://datacommons.org/browser/geoId/23")) ?wo coso:analyzedSample ?n . ?n coso:fromSamplePoint ?x .  }` |
| `sample_point.rdf_type.egad` | 72,317 | `CONSTRUCT { ?n rdf:type ?x } WHERE { ?n a egad:EGAD-SamplePoint . ?n rdf:type ?x . FILTER(isIRI(?x)) }` |
| `sample_point.rdf_type.wqp` | 448 | `CONSTRUCT { ?n rdf:type ?x } WHERE { ?wo a wqp:Observation ; coso:observedAtSamplePoint ?n . ?n kwg:sfWithin ?mt . FILTER(STRSTARTS(STR(?mt), "https://datacommons.org/browser/geoId/23")) ?n rdf:type ?x . FILTER(isIRI(?x)) }` |
| `sample_point.coso_ofFeatureType.egad` | 10,331 | `CONSTRUCT { ?n coso:ofFeatureType ?x } WHERE { ?n a egad:EGAD-SamplePoint . ?n coso:ofFeatureType ?x .  }` |
| `sample_point.coso_ofFeatureType.wqp` | 0 | `CONSTRUCT { ?n coso:ofFeatureType ?x } WHERE { ?wo a wqp:Observation ; coso:observedAtSamplePoint ?n . ?n kwg:sfWithin ?mt . FILTER(STRSTARTS(STR(?mt), "https://datacommons.org/browser/geoId/23")) ?n coso:ofFeatureType ?x .  }` |
| `sample_point.kwg_sfWithin.egad` | 4,458 | `CONSTRUCT { ?n kwg:sfWithin ?x } WHERE { ?n a egad:EGAD-SamplePoint . ?n kwg:sfWithin ?x . FILTER(STRSTARTS(STR(?x), "https://datacommons.org/browser/geoId/")) }` |
| `sample_point.kwg_sfWithin.wqp` | 64 | `CONSTRUCT { ?n kwg:sfWithin ?x } WHERE { ?wo a wqp:Observation ; coso:observedAtSamplePoint ?n . ?n kwg:sfWithin ?mt . FILTER(STRSTARTS(STR(?mt), "https://datacommons.org/browser/geoId/23")) ?n kwg:sfWithin ?x . FILTER(STRSTARTS(STR(?x), "https://datacommons.org/browser/geoId/")) }` |
| `sample_point.rdfs_label.egad` | 10,331 | `CONSTRUCT { ?n rdfs:label ?x } WHERE { ?n a egad:EGAD-SamplePoint . ?n rdfs:label ?x .  }` |
| `sample_point.rdfs_label.wqp` | 64 | `CONSTRUCT { ?n rdfs:label ?x } WHERE { ?wo a wqp:Observation ; coso:observedAtSamplePoint ?n . ?n kwg:sfWithin ?mt . FILTER(STRSTARTS(STR(?mt), "https://datacommons.org/browser/geoId/23")) ?n rdfs:label ?x .  }` |
| `substance.rdf_type.all` | 502 | `CONSTRUCT { ?n rdf:type ?x } WHERE { ?n a coso:Substance . FILTER(STRSTARTS(STR(?n), "http://w3id.org/DSSTox/v1/DTXSID")) ?n rdf:type ?x . FILTER(isIRI(?x)) }` |
| `substance.rdfs_label.all` | 69 | `CONSTRUCT { ?n rdfs:label ?x } WHERE { ?n a coso:Substance . FILTER(STRSTARTS(STR(?n), "http://w3id.org/DSSTox/v1/DTXSID")) ?n rdfs:label ?x .  }` |
| `substance.skos_altLabel.all` | 25 | `CONSTRUCT { ?n skos:altLabel ?x } WHERE { ?n a coso:Substance . FILTER(STRSTARTS(STR(?n), "http://w3id.org/DSSTox/v1/DTXSID")) ?n skos:altLabel ?x .  }` |
| `substance.dsstox_hasCASRN.all` | 40 | `CONSTRUCT { ?n dsstox:hasCASRN ?x } WHERE { ?n a coso:Substance . FILTER(STRSTARTS(STR(?n), "http://w3id.org/DSSTox/v1/DTXSID")) ?n dsstox:hasCASRN ?x .  }` |

The per-query results are kept in `base/parts/` (not in git), and `base/base_summary.json` holds this table in machine-readable form.
