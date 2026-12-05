# Statistics of the human combined graph (round 2)

The graph that the ground-truth queries run on: SAWGraph's Maine data (`base/maine_base_r2.nt.gz`), the three ContaminOSO ontology files, the human build's `extension.ttl` and the TDB rows loaded with its `mapping.json` (`tdb_data.ttl`). Human build: branch `human-build-v2`, commit `39a55ce`. Every number is a count from a SPARQL query on the pyoxigraph store (`slm/kg_stats.py`, numbers in `results/kg_stats_r2.json`).

## Triples

| Part | Triples |
|---|---:|
| SAWGraph Maine data (base graph, round 2) | 10,544,900 |
| ContaminOSO ontology files | 674 |
| Human extension ontology (`extension.ttl`) | 101 |
| TDB rows as loaded (`tdb_data.ttl`) | 40,792 |
| **Total** | **10,586,467** |

Triples that occur in two parts: extension and contaminoso 0, extension and tdb_data 0, extension and base 0, contaminoso and tdb_data 0, contaminoso and base 0, tdb_data and base 52.

## The extension ontology

| Kind | Declared in `extension.ttl` | In the build's namespace | Names (own namespace) |
|---|---:|---:|---:|
| classes | 6 | 4 | `RemovalResult`, `Scale`, `Study`, `TreatmentProcess` |
| object properties | 4 | 4 | `fromStudy`, `hasScale`, `ofSubstance`, `usedProcess` |
| datatype properties | 10 | 7 | `author`, `removalQualifier`, `removalRaw`, `removalType`, `removalValue`, `waterType`, `year` |
| individuals | 4 | 4 | `BenchScale`, `FullScale`, `OtherScale`, `PilotScale` |

Declared outside the namespace (the upper-level link to Schema.org): `schema:CreativeWork`, `schema:Observation`, `schema:author`, `schema:datePublished`, `schema:value`.

## Instances per class, TDB part

| Class | Instances |
|---|---:|
| `ext:RemovalResult` | 3,783 |
| `ext:Study` | 176 |
| `coso:Substance` | 99 |
| `ext:TreatmentProcess` | 23 |

`ext:Scale` has four fixed individuals, declared in the ontology. Rows that use each: `ext:BenchScale` 2,193, `ext:FullScale` 802, `ext:PilotScale` 499, `ext:OtherScale` 90.

## Triples per property, TDB part

| Property | Triples |
|---|---:|
| `ext:ofSubstance` | 7,025 |
| `rdf:type` | 4,081 |
| `rdfs:label` | 4,081 |
| `ext:usedProcess` | 3,783 |
| `ext:fromStudy` | 3,783 |
| `ext:waterType` | 3,663 |
| `ext:hasScale` | 3,584 |
| `ext:removalType` | 3,473 |
| `ext:removalRaw` | 3,282 |
| `ext:removalValue` | 3,016 |
| `ext:removalQualifier` | 493 |
| `ext:year` | 176 |
| `dcterms:identifier` | 176 |
| `ext:author` | 176 |

## Instances per class, SAWGraph part

| Class | Instances |
|---|---:|
| `owl:Thing` | 944,277 |
| `sosa:Observation` | 835,598 |
| `coso:ContaminantObservation` | 835,598 |
| `coso:ContaminantSampleObservation` | 835,598 |
| `me_egad:EGAD-PFAS-Observation` | 833,201 |
| `coso:MaterialSample` | 63,815 |
| `sosa:Sample` | 63,815 |
| `me_egad:EGAD-Sample` | 63,744 |
| `coso:WaterSample` | 54,986 |
| `coso:WaterSampleBySource` | 52,438 |
| `coso:WaterSampleByTreatment` | 48,672 |
| `coso:GroundWaterSample` | 46,212 |
| `me_egad:DefEGADGroundWaterSample` | 46,212 |
| `geo:Feature` | 42,638 |
| `geo:SpatialObject` | 42,638 |
| `sosa:FeatureOfInterest` | 42,338 |
| `http://hyfo.spatialai.org/v1/hyfo#WaterFeatureRepresentation` | 32,243 |
| `hyf:HY_CatchmentRealization` | 32,243 |
| `hyf:HY_ElementaryFlowPath` | 32,243 |
| `hyf:HY_FlowPath` | 32,243 |
| `me_egad:DefEGADRawWaterSample` | 26,650 |
| `coso:RawWaterSample` | 26,650 |
| `coso:TreatedWaterSample` | 22,170 |
| `me_egad:DefEGADTreatedWaterSample` | 22,170 |
| `frs:FRS-Facility` | 12,271 |
| `coso:SamplePoint` | 10,395 |
| `coso:Point` | 10,395 |
| `me_egad:EGAD-SamplePoint` | 10,331 |
| `me_egad:DefEGADFilteredWaterSample` | 9,138 |
| `coso:FilteredWaterSample` | 9,138 |
| `coso:SolidMaterialSample` | 7,558 |
| `coso:SoilSample` | 6,724 |
| `me_egad:DefEGADSoilSample` | 6,724 |
| `coso:WasteWaterSample` | 3,904 |
| `me_egad:DefEGADWasteWaterSample` | 3,904 |
| `coso:BiotaSample` | 3,339 |
| `coso:AnimalMaterialSample` | 2,989 |
| `coso:AnimalTissueSample` | 2,483 |
| `http://w3id.org/sawgraph/v1/us-wqp#Observation` | 2,397 |
| `owl:NamedIndividual` | 2,165 |
| `fio:Industry` | 2,125 |
| `http://w3id.org/fio/v1/naics#NAICS-Industry` | 2,125 |
| `rdfs:Resource` | 2,125 |
| `coso:SurfaceWaterSample` | 2,000 |
| `me_egad:DefEGADSurfaceWaterSample` | 2,000 |
| `http://w3id.org/fio/v1/naics#NAICS-IndustryCode` | 1,701 |
| `me_egad:DefEGADFishFillet` | 1,474 |
| `coso:SedimentSample` | 636 |
| `me_egad:DefEGADSedimentSample` | 636 |
| `frs:EPA-PFAS-Facility` | 365 |
| `coso:PlantMaterialSample` | 350 |
| `me_egad:DefEGADDrinkingWaterSample` | 322 |
| `coso:DrinkingWaterSample` | 322 |
| `http://w3id.org/fio/v1/naics#NAICS-IndustryGroup` | 308 |
| `coso:AnimalMilkSample` | 188 |
| `me_egad:DefEGADSolidWasteSample` | 178 |
| `coso:SolidWasteSample` | 178 |
| `me_egad:DefEGADWholeMarineAnimal` | 108 |
| `coso:Substance` | 101 |
| `http://w3id.org/DSSTox/v1/ChemicalEntity` | 101 |
| `http://w3id.org/fio/v1/naics#NAICS-IndustrySubsector` | 96 |
| `coso:AnimalOrganSample` | 86 |
| `http://w3id.org/sawgraph/v1/us-wqp#DefWQPSampleFromSurfaceWaterFeature` | 71 |
| `http://w3id.org/sawgraph/v1/us-wqp#DefWQPTissueSample` | 71 |
| `http://w3id.org/sawgraph/v1/us-wqp#Sample` | 71 |
| `http://w3id.org/sawgraph/v1/us-wqp#Site` | 64 |
| `coso:AnimalBloodSample` | 58 |
| `http://w3id.org/DSSTox/v1/PFAS` | 40 |
| `http://w3id.org/pfas/v1/PerFAs` | 34 |
| `me_egad:DefEGADSolidMaterials` | 20 |
| `http://w3id.org/fio/v1/naics#NAICS-IndustrySector` | 20 |
| `http://w3id.org/pfas/v1/PFAAs` | 18 |
| `http://w3id.org/pfas/v1/PFCA` | 11 |
| `http://w3id.org/pfas/v1/PFEAs` | 9 |
| `http://w3id.org/pfas/v1/PFSA` | 7 |
| `http://w3id.org/pfas/v1/FASAs` | 6 |
| `http://w3id.org/pfas/v1/PolyFAs` | 6 |
| `http://w3id.org/pfas/v1/FTs` | 6 |
| `coso:PlantAbovegroundSample` | 6 |
| `http://w3id.org/pfas/v1/PFECA` | 5 |
| `http://w3id.org/pfas/v1/PFESA` | 4 |
| `coso:PlantUndergroundSample` | 4 |
| `http://w3id.org/pfas/v1/FTCA` | 3 |
| `http://w3id.org/pfas/v1/FTSA` | 3 |
| `http://w3id.org/pfas/v1/N-EtFASA` | 2 |
| `http://w3id.org/pfas/v1/N-MeFASA` | 2 |
| `http://w3id.org/pfas/v1/FASAA` | 1 |
| `http://w3id.org/pfas/v1/N-MeFASAA` | 1 |
| `http://w3id.org/pfas/v1/N-EtFASAA` | 1 |

## The join between the two sources

A TDB row is linked by `ext:ofSubstance` to the node of its compound. When `build_pack/substance_crosswalk.csv` lists SAWGraph substances for the compound, that node is the SAWGraph substance itself (both of them when SAWGraph keeps the acid and its anion apart); otherwise the loader makes a new node.

| Count | Number |
|---|---:|
| TDB rows | 3,783 |
| TDB rows linked to a substance node | 3,769 |
| TDB compounds (distinct names) | 79 |
| TDB compounds whose node is a SAWGraph substance | 32 |
| TDB compounds whose SAWGraph substance has at least one observation in the Maine data | 32 |
| Substance nodes the TDB rows link to | 99 |
| ... that are SAWGraph (DSSTox) substances | 52 |
| ... that have at least one observation in the Maine data | 52 |
| ... that have at least one detected (numeric) result in the Maine data | 49 |
| SAWGraph substances with at least one observation in the Maine data | 79 |
| TDB rows whose substance has at least one observation in the Maine data | 3,558 |
