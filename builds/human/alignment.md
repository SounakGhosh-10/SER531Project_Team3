# Upper-level alignment (human build, round 2)

Owner: Aarchi. Upper-level ontology: Schema.org (https://schema.org/), prefix `schema:`.
Second, existing link: Google Data Commons, through SAWGraph's places.

Prefixes used below:

```turtle
@prefix ext:     <http://w3id.org/sawgraph-tdb/human#> .
@prefix schema:  <https://schema.org/> .
@prefix coso:    <http://w3id.org/coso/v1/contaminoso#> .   # check against ontologies/contaminoso__v1__contaminoso_core.ttl
@prefix owl:     <http://www.w3.org/2002/07/owl#> .
@prefix rdfs:    <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos:    <http://www.w3.org/2004/02/skos/core#> .
```

## Links for Jason to add to extension.ttl

| # | Our term | Axiom | Schema.org term | Reasoning |
|---|----------|-------|-----------------|-----------|
| 1 | `ext:Study` | `rdfs:subClassOf` | `schema:CreativeWork` | Each Study is one TDB reference with authors and a year. TDB references include journal papers, reports and conference papers, so we use CreativeWork, Schema.org's general type for any written work, rather than the narrower ScholarlyArticle. |
| 2 | `ext:RemovalResult` | `rdfs:subClassOf` | `schema:Observation` | Each result is one measured value (percent removal) of one substance under one process, which is a Schema.org Observation: a value measured about something. |
| 3 | `ext:removalValue` | `rdfs:subPropertyOf` | `schema:value` | It holds the numeric value of the observation; `schema:value` is the value property Observation already carries (via QuantitativeValue). |
| 4 | `ext:author` | `rdfs:subPropertyOf` | `schema:author` | Same meaning: who wrote the study. *Caveat: Schema.org expects a Person or Organization, ours is a plain string. Acceptable since we do not import Schema.org, and the reasoner will not see a conflict.* |
| 5 | `ext:year` | `rdfs:subPropertyOf` | `schema:datePublished` | The study's year is its publication date at year precision (`xsd:gYear`). |
| 6 | `coso:Substance` | `skos:closeMatch` | `schema:ChemicalSubstance` | ChemicalSubstance is "a portion of matter of constant composition", which matches a PFAS compound or isomer. We use `skos:closeMatch` rather than `owl:equivalentClass` because `coso:Substance` is not our class, and an equivalence would make claims about every coso substance. |
| 7 | `ext:usedProcess`, `ext:fromStudy`, `ext:TreatmentProcess`, `ext:Scale` | none | — | No Schema.org term fits without stretching it. Left unaligned on purpose. |

Turtle to paste (or enter the same axioms in Protégé):

```turtle
ext:Study         rdfs:subClassOf    schema:CreativeWork .
ext:RemovalResult rdfs:subClassOf    schema:Observation .
ext:removalValue  rdfs:subPropertyOf schema:value .
ext:author        rdfs:subPropertyOf schema:author .
ext:year          rdfs:subPropertyOf schema:datePublished .
coso:Substance    skos:closeMatch    schema:ChemicalSubstance .
```

Protégé note: when adding 4 and 5, Protégé will ask for `schema:author` / `schema:datePublished` and create them as datatype properties (because our properties are datatype properties). That is fine. Declare `schema:value` as a datatype property too, so HermiT does not complain about a property being used both ways.

## Existing link: Google Data Commons

SAWGraph uses Google Data Commons place IRIs as its town identifiers: sample points are `kwg-ont:sfWithin` (and `spatial:connectedTo`) `https://datacommons.org/browser/geoId/<FIPS>`. The county questions (S1, S2, B1) select towns by that geoId prefix (23005 Cumberland, 23011 Kennebec). So every TDB result we join to a SAWGraph sample point is already one hop from a Data Commons place, with no extra axiom.

Example, from sawgraph_example.ttl (town geoId 2300528240, in Cumberland County 23005):

```turtle
me_egad_data:d.egad.samplePoint.102942
    kwg-ont:sfWithin <https://datacommons.org/browser/geoId/2300528240> .
```
