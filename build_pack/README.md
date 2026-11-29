# Build task: add the EPA Treatability Database to SAWGraph

## Goal

SAWGraph is a knowledge graph of PFAS contamination data. For Maine it holds sample observations: which PFAS compound was measured, in which sample, at which sample point (for example a private drinking-water well), and the result. It is modelled with the ContaminOSO ontology (prefix `coso:`).

The EPA Drinking Water Treatability Database (TDB) records studies of treatment processes. Each row reports how much of one PFAS compound one treatment process removed in one study, at bench, pilot or full scale.

Your task is to extend ContaminOSO so that the TDB's PFAS rows can be loaded as a graph that joins SAWGraph. The combined graph must be able to answer the twelve questions in `competency_questions.md`.

## What you receive

| File | What it is |
|---|---|
| `competency_questions.md` | The twelve questions the combined graph must answer, with the definitions they rely on |
| `tdb_schema.md` | The TDB columns, their meanings and their values |
| `tdb_sample_rows.csv` | 20 of the 3,783 TDB PFAS rows |
| `substance_crosswalk.csv` | Each TDB compound name, its CAS number, and the SAWGraph substance IRIs it corresponds to |
| `sawgraph_example.ttl` | Real SAWGraph triples for one PFOS observation at a Maine private well: the observation, its result, sample, sample point and substance |
| `../ontologies/contaminoso__v1__contaminoso_core.ttl` | ContaminOSO core, the ontology you extend |
| `../ontologies/contaminoso__v1__contaminoso_dsstox_ext.ttl` | ContaminOSO extension for DSSTox substances |
| `../ontologies/contaminoso__v1__contaminoso_materialSample_ext.ttl` | ContaminOSO extension for sample material types |
| `mapping_format.md`, `mapping_template.json` | The format of the mapping file |

## What you hand in

Two files, in `builds/<builder>/`:

1. **`extension.ttl`**: an OWL ontology in Turtle.
   - Ontology IRI: `http://w3id.org/sawgraph-tdb/<builder>`
   - New terms go in the namespace `http://w3id.org/sawgraph-tdb/<builder>#` (prefix `ext:`).
   - You may reuse ContaminOSO terms. The three ContaminOSO files are always loaded alongside your extension.
2. **`mapping.json`**: which TDB columns become which classes, properties and links, in the format of `mapping_format.md`.
   - A shared loader turns all 3,783 TDB rows into RDF using your mapping.
   - Do not write instance data yourself.

## Rules

- Don't edit the ContaminOSO files. Put everything new in `extension.ttl`.
- Declare every class and property that `mapping.json` uses, in `extension.ttl` or in the ContaminOSO files:
  - classes as `owl:Class`
  - properties that point to another node as `owl:ObjectProperty`
  - properties that hold a value as `owl:DatatypeProperty`
- SAWGraph's existing data stays as it is. Your graph is loaded next to it.
- The scope is the TDB PFAS rows. You don't need to model SAWGraph's observations, facilities or hydrology: they already exist.

## Checking your work

The loader checks both files and reports every problem it finds:

```
python loader/load_tdb.py builds/<builder> --check   # check only
python loader/load_tdb.py builds/<builder>           # check, then write builds/<builder>/tdb_data.ttl
```
