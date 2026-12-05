# Human build, round 2: notes

## Design decisions

### Study year typed as `xsd:integer`, not `xsd:gYear` (Jason)

The design table in `build_pack/HUMAN_ARM_ROUND2.md` gives `year` the type `xsd:gYear`. HermiT does not support `xsd:gYear`, because it is not in the OWL 2 datatype map, so it refuses to run on an ontology that uses it as the range of `ext:year` (step 7 could not be completed), and on loaded data that contains gYear values.

Every TDB year cell is a plain year (2004 to 2022), so:

- `mapping.json` writes `year` as `xsd:integer` (one-line change to Sairaj's mapping)
- `extension.ttl` gives `ext:year` the range `xsd:integer`

With this, HermiT finds the ontology, the three ContaminOSO files and all 3,783 loaded TDB rows consistent.

Effects on other files:

- `alignment.md` row 5 still describes the year as `xsd:gYear`.
- Gold query T2 returns the study year as an `xsd:integer` instead of an `xsd:gYear`. If the Qwen builds keep `xsd:gYear`, answers should be compared by value, not by datatype.
