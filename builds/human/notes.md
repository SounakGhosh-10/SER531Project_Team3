# Human build: T3, B1 and B2

These paths use `extension.ttl` and `mapping.json`. The TDB queries were tested against the loaded TDB graph. The supplied SAWGraph example contains one observation, so B1 and B2 results are limited to that example.

## T3: Which PFAS have full-scale granular activated carbon studies on groundwater?

![T3 graph path](t3_path.png)

Each `ext:TreatmentResult` represents one TDB row. Follow `ext:hasSubstance` to its compound and `ext:hasTreatmentProcess` to its process. Filter that same row for full scale and groundwater, and the process for granular activated carbon. The loader's substance mapping uses crosswalk IRIs where available and local substance IRIs otherwise.

```sparql
PREFIX ext:  <http://w3id.org/sawgraph-tdb/human#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT DISTINCT ?substance ?name
WHERE {
  ?row a ext:TreatmentResult ;
       ext:hasSubstance ?substance ;
       ext:hasTreatmentProcess ?process ;
       ext:scale ?scale ;
       ext:waterType ?water .
  ?process rdfs:label ?processName .
  ?substance rdfs:label ?name .
  FILTER(
    STR(?scale) = "Full" &&
    STR(?water) = "Ground Water" &&
    STR(?processName) = "Granular Activated Carbon"
  )
}
ORDER BY ?name
```

**Answer:** PFBA, PFBS, PFDA, PFHpA, PFHpS, PFHxA, PFHxS, PFHxS (branched), PFHxS (linear), PFNA, PFOA, PFOS, PFOS (branched), PFOS (linear), and PFPeA. These are distinct TDB names; the crosswalk can associate a name with multiple IRIs. Additional SAWGraph labels can also appear when querying a combined graph.

## B1: Which treatment processes have a full-scale study reporting at least 90% PFOS removal, for private drinking-water wells in Cumberland County with a PFOS result above the federal limit?

![B1 graph path](b1_path.png)

On the SAWGraph side, follow a PFOS observation to its result and sample point; use the point's feature type and containing town to identify qualifying wells. The result must be numeric, in ng/L, and above 4.0. The observation and the TDB result connect through the same PFOS DSSTox IRI. On the TDB side, follow the result to its treatment process and filter that same row for full scale and a percent-removal value of at least 90.

```sparql
PREFIX ext:    <http://w3id.org/sawgraph-tdb/human#>
PREFIX coso:   <http://w3id.org/coso/v1/contaminoso#>
PREFIX dsstox: <http://w3id.org/DSSTox/v1/>
PREFIX me:     <http://w3id.org/sawgraph/v1/me-egad#>
PREFIX kwg:    <http://stko-kwg.geog.ucsb.edu/lod/ontology/>
PREFIX unit:   <http://qudt.org/vocab/unit/>
PREFIX rdfs:   <http://www.w3.org/2000/01/rdf-schema#>

SELECT DISTINCT ?well ?processName
WHERE {
  ?observation coso:ofDSSToxSubstance dsstox:DTXSID3031864 ;
               coso:observedAtSamplePoint ?well ;
               coso:hasResult ?result .
  ?well coso:ofFeatureType me:featureType.PWSW ;
        kwg:sfWithin ?town .
  ?result coso:measurementValue ?measurement ;
          coso:measurementUnit unit:NanoGM-PER-L .
  FILTER(
    STRSTARTS(STR(?town), "https://datacommons.org/browser/geoId/23005") &&
    isNumeric(?measurement) && ?measurement > 4.0
  )

  ?row a ext:TreatmentResult ;
       ext:hasSubstance dsstox:DTXSID3031864 ;
       ext:hasTreatmentProcess ?process ;
       ext:scale ?scale ;
       ext:removalType ?removalType ;
       ext:removalValue ?removal .
  ?process rdfs:label ?processName .
  FILTER(
    STR(?scale) = "Full" &&
    STR(?removalType) = "Percent Removal" &&
    ?removal >= 90
  )
}
ORDER BY ?well ?processName
```

**Answer for the supplied example well:** Granular Activated Carbon, Ion Exchange, and Membrane Separation. These processes have matching TDB results for PFOS; the results do not establish that they were installed or studied at that well. The mapping does not identify the publications, and the example cannot establish the full set of qualifying wells.

The filter follows the pack's stated value-and-type definition. The mapping also preserves qualifiers; among the qualifying PFOS rows in this test, qualifiers were either absent or `>`.

## B2: Which PFAS detected in Maine groundwater samples have no treatability study in the TDB?

![B2 graph path](b2_path.png)

Follow a SAWGraph PFAS observation to a groundwater sample, a numeric measurement, and the observed substance. Check whether any loaded `ext:TreatmentResult` has an `ext:hasSubstance` link to that same substance IRI. `FILTER NOT EXISTS` selects substances with no such row in the loaded TDB graph; no special absence instance is created.

```sparql
PREFIX ext:  <http://w3id.org/sawgraph-tdb/human#>
PREFIX coso: <http://w3id.org/coso/v1/contaminoso#>
PREFIX me:   <http://w3id.org/sawgraph/v1/me-egad#>

SELECT DISTINCT ?substance
WHERE {
  ?observation a me:EGAD-PFAS-Observation ;
               coso:analyzedSample ?sample ;
               coso:hasResult ?result ;
               coso:ofDSSToxSubstance ?substance .
  ?sample coso:sampleOfMaterialType me:sampleMaterialType.GW .
  ?result coso:measurementValue ?measurement .
  FILTER(isNumeric(?measurement))

  FILTER NOT EXISTS {
    ?row a ext:TreatmentResult ;
         ext:hasSubstance ?substance .
  }
}
ORDER BY ?substance
```

**Answer for the supplied example:** No unmatched substance. Its numeric PFOS groundwater observation was excluded because TDB rows link to the same PFOS IRI. The example has no unmatched detection, so the positive case and the Maine-wide answer remain unverified. An absent match means no matching row in this loaded TDB and crosswalk, not that no study exists anywhere.

## Verification and mapping limits

The loader validated the extension and mapping and loaded 3,783 rows. A direct Python spot check compared all 20 supplied sample rows to the generated graph, including values, processes and crosswalk links, with no mismatches. Independent graph traversal agreed with the T3 names and B1 process results. The complete source CSV and SAWGraph dataset were not independently checked.

The mapping does not represent study references, authors, or years needed for T2. Crosswalk entries without SAWGraph IRIs, including some isomers, remain local substances and do not automatically join to SAWGraph.
