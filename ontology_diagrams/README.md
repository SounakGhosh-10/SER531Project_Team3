# Ontology diagrams

Four ontologies from the final round, each drawn together with the same example row of the
EPA Drinking Water Treatability Database (TDB) as that build's own mapping loaded it.

The example row is `r1612`: PFOS, granular activated carbon, full scale, ground water,
removal cell `>95#`, study reference 2570 (Danko, 2018).

| Diagram | Build | Ontology file |
|---|---|---|
| [Reference ontology](#reference-ontology-human-build) | human build | `builds/human/extension.ttl` on branch `human-build-v2` |
| [Qwen3.5-27B](#qwen35-27b-build-27b-r2-s1) | `27b-r2-s1` | `builds/qwen3.5-27b-r2-s1/extension.ttl` |
| [Qwen3.5-9B](#qwen35-9b-build-9b-r2-s1) | `9b-r2-s1` | `builds/qwen3.5-9b-r2-s1/extension.ttl` |
| [Qwen3.5-4B](#qwen35-4b-build-4b-r2-s1) | `4b-r2-s1` | `builds/qwen3.5-4b-r2-s1/extension.ttl` |

## How to read a diagram

- Blue box: a class that the ontology declares itself.
- Grey box: a class reused from ContaminOSO or Schema.org.
- Purple box: an individual, either a node that the loader created for the row or an
  individual declared in the ontology.
- Black arrow: an object property. An arrow labelled `a` gives the class of a node.
- Green arrow: a datatype property, shown with its value and datatype.
- Orange note under a property: the Schema.org property it is a subproperty of.

Each diagram is also available as a vector PDF with the same file name.

## Reference ontology (human build)

![Reference ontology with the example row](reference.png)

One node stands for the row. It links to a treatment process, a study, a scale individual and
two nodes labelled PFOS. Those two are the existing SAWGraph substance nodes for PFOS (the acid
and its anion), so the row is joined to the contamination data without creating a new compound
node. The removal is kept four ways: raw text, qualifier, number and type.

PDF: [reference.pdf](reference.pdf)

## Qwen3.5-27B (build `27b-r2-s1`)

![Qwen3.5-27B ontology with the example row](qwen3.5-27b-r2-s1.png)

The row node links directly to both SAWGraph substance nodes for PFOS. Scale, water type and
removal qualifier are nodes of their own instead of plain values, and the raw removal text is
kept on the row node.

PDF: [qwen3.5-27b-r2-s1.pdf](qwen3.5-27b-r2-s1.pdf)

## Qwen3.5-9B (build `9b-r2-s1`)

![Qwen3.5-9B ontology with the example row](qwen3.5-9b-r2-s1.png)

All twelve TDB columns sit as values on the row node at the lower left, and several are repeated
on separate nodes. The compound nodes at the top are new nodes, not the SAWGraph substance
nodes, so this build does not join the two sources.

PDF: [qwen3.5-9b-r2-s1.pdf](qwen3.5-9b-r2-s1.pdf)

## Qwen3.5-4B (build `4b-r2-s1`)

![Qwen3.5-4B ontology with the example row](qwen3.5-4b-r2-s1.png)

The row is split into two nodes. One carries the raw removal text as its label, and the other
carries the links to the process, the scale, the water type and the two SAWGraph substance
nodes for PFOS.

PDF: [qwen3.5-4b-r2-s1.pdf](qwen3.5-4b-r2-s1.pdf)

## How the diagrams were made

Each diagram was drawn with `kg_diagrams.py` from the build's `extension.ttl` plus the triples
that the shared loader (`loader/load_tdb.py`) produced for row `r1612` with that build's
`mapping.json`. Nothing was added that the build did not produce. Named individuals that the row
does not link to are left out, and long values are shortened.

Diagrams of the first-round builds and of the ContaminOSO files are in `figures_new/`.
