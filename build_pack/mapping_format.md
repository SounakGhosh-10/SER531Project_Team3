# Mapping file format (`mapping.json`)

The mapping tells the shared loader how to turn each TDB row into RDF. It is a JSON object with three keys:

```json
{
  "builder": "<builder>",
  "prefixes": { "ext": "http://w3id.org/sawgraph-tdb/<builder>#" },
  "nodes": [ ... ]
}
```

- **`builder`:** your builder id, the same as your folder name in `builds/`.
- **`prefixes`:** every prefix you use, mapped to its namespace IRI. `rdf`, `rdfs`, `owl`, `xsd`, `skos` and `dcterms` are predefined. Add `coso` (`http://w3id.org/coso/v1/contaminoso#`) and any other prefix yourself.
- **`nodes`:** the kinds of node to create, described below.

## Nodes

Each entry in `nodes` describes one kind of node:

```json
{
  "id": "x",
  "class": "ext:SomeClass",
  "one_per": "row",
  "label": "{columnA} / {columnB}",
  "values": [ { "column": "columnC", "property": "ext:someValue", "datatype": "xsd:decimal" } ],
  "links":  [ { "property": "ext:someLink", "node": "y" } ]
}
```

| Key | Required | Meaning |
|---|---|---|
| `id` | yes | A short name for this kind of node, used by `links`. Letters, digits and `_`; starts with a letter. |
| `class` | yes | The class (or a list of classes) every node of this kind gets as `rdf:type`. |
| `one_per` | yes | How many nodes to create. See the next table. |
| `label` | no | A template for `rdfs:label`. `{column}` is replaced by that column's value in the row. |
| `values` | no | Columns whose value becomes a literal on the node, through a datatype property. |
| `links` | no | Object properties from this node to other nodes. |

### `one_per`

| Value | Nodes created |
|---|---|
| `"row"` | One node per TDB row |
| a column name, e.g. `"columnA"` | One node per distinct value of that column, shared by every row with that value. Rows where the column is blank get no node. |
| a list of columns, e.g. `["columnA", "columnB"]` | One node per distinct combination of those columns |
| `"substance"` | The compound in `form_of_contaminant`. If `substance_crosswalk.csv` lists SAWGraph substance IRIs for it, those existing IRIs are used (all of them, when there are two). Otherwise one new node is created per compound name. |

The loader creates the node IRIs. You don't choose them.

### `values`

```json
{ "column": "columnC", "property": "ext:someValue", "datatype": "xsd:decimal" }
```

- `datatype` is one of `xsd:string` (the default), `xsd:decimal`, `xsd:integer` or `xsd:gYear`.
- Blank cells are skipped. Cells that don't fit the datatype are skipped and counted in the load report.
- `property` must be declared as `owl:DatatypeProperty`. The exceptions are `rdfs:label`, `rdfs:comment`, `skos:prefLabel`, `skos:altLabel`, `skos:notation`, `dcterms:identifier`, `dcterms:title`, `dcterms:creator`, `dcterms:date` and `dcterms:source`, which can be used without declaring them.

### `links`

A link takes one of two forms:

```json
{ "property": "ext:someLink", "node": "y" }
```

Links this node to the node of kind `y` made from the same row.

```json
{ "property": "ext:someLink", "column": "columnD", "map": { "value 1": "ext:IndividualOne", "value 2": "ext:IndividualTwo" } }
```

Links this node to a fixed individual chosen by the cell value. Each individual must be declared in `extension.ttl`, for example `ext:IndividualOne a ext:SomeClass .` Cell values missing from `map` are skipped and counted in the load report.

`property` must be declared as `owl:ObjectProperty` in both forms.

## What the loader does with a row

1. It creates (or reuses) one node for each entry in `nodes`, following `one_per`.
2. It adds each node's `class`, `label` and `values`.
3. It adds each node's `links`.

`mapping_template.json` is an empty skeleton to start from.
