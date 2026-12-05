# Submission files

The assignment asks for the OWL files and the paper. This folder collects the OWL files in one place. Nothing here is new work: every file is a copy or a format conversion of a build that lives elsewhere in the repo.

## OWL files (`owl/`)

Each ontology is here twice: the original Turtle file (`.ttl`, byte-for-byte as handed in) and the same triples in RDF/XML (`.owl`), written with rdflib 7.6.0. Every `.owl` file was read back and checked to contain exactly the triples of its `.ttl` file. Both formats open in Protégé.

### Human-engineered (`owl/human/`)

There are two human builds, by two team members, on two branches. They were not merged into one.

| File | Source | Author | Content |
|---|---|---|---|
| `human-build.ttl`, `human-build.owl` | branch `human-build`, commit `88f3e14`, `builds/human/extension.ttl` | Jason Penilla | 19 triples: 2 classes, 2 object properties, 6 datatype properties |
| `human-build-sairaj.ttl`, `human-build-sairaj.owl` | branch `human-build-sairaj`, commit `815f76c`, `builds/human/extension.ttl` | Sairaj Dalvi | 27 triples: 5 classes, 4 object properties, 6 datatype properties, 4 individuals |
| `human-build_data.ttl` | the 3,783 TDB PFAS rows loaded with the `human-build` mapping by `loader/load_tdb.py` (evaluation job 1254168) | | 32,346 triples of instance data |
| `human-build-sairaj_data.ttl` | the same rows loaded with the `human-build-sairaj` mapping (evaluation job 1284216) | | 37,411 triples of instance data |

Both ontologies use the ontology IRI `http://w3id.org/sawgraph-tdb/human`. They extend ContaminOSO, whose files are in `ontologies/` (`contaminoso__v1__contaminoso_core.ttl`, `..._dsstox_ext.ttl`, `..._materialSample_ext.ttl`). The mapping files that go with them are on the two branches (`builds/human/mapping.json`).

### LLM-generated (`owl/llm/`)

One file pair per Qwen3.5 build whose `extension.ttl` parses, copied from `builds/<builder>/extension.ttl`. Their instance data is in `builds/<builder>/tdb_data.ttl`.

| Builder | Files here | Status in the experiment |
|---|---|---|
| `qwen3.5-27b-s1`, `-s2`, `-s3` | `.ttl` and `.owl` | passed the feedback loop |
| `qwen3.5-9b-s1`, `-s2`, `-s3` | `.ttl` and `.owl` | passed the feedback loop |
| `qwen3.5-4b-s1`, `-s3` | `.ttl` and `.owl` | passed the feedback loop |
| `qwen3.5-4b-s2` | `.ttl` and `.owl` | failed after 5 attempts: the ontology parses, the mapping does not load |
| `qwen3.5-2b-s2` | `.ttl` only | failed after 5 attempts: the Turtle has a syntax error (line 40), so it cannot be converted |
| `qwen3.5-2b-s1`, `-s3` | none | failed after 5 attempts: no ontology file was produced |

Scores for every build are in `results/RESULTS.md`; the second human build's scores are in `results/metrics_human-build-sairaj/human.json`.

## Round 2 files (added 5 December 2026)

Round 2 added one merged human build and twelve new Qwen3.5 builds. Their ontologies are in the same two folders, in the same form as round 1: the Turtle file byte for byte as the builder wrote it, and the same triples in RDF/XML written with rdflib and read back (`slm/make_submission_r2.py`). No round 1 file was changed or removed.

### Human-engineered, round 2 (`owl/human/`)

| File | Source | Content |
|---|---|---|
| `human-build-v2.ttl`, `human-build-v2.owl` | branch `human-build-v2`, commit `39a55ce`, `builds/human/extension.ttl` | 101 triples: 6 classes, 4 object properties, 10 datatype properties, 4 individuals (two of the classes and three of the datatype properties are the Schema.org terms it ties its own terms to) |
| `human-build-v2_data.ttl` | the 3,783 TDB PFAS rows loaded with the `human-build-v2` mapping by `loader/load_tdb.py` (evaluation of 5 December, `results/work_r2/human/`) | 40,792 triples of instance data |

This is the one human build of round 2, merged from the two round 1 builds, and the ground truth of the round 2 comparison (`results/COMPARISON_r2.md`). Its mapping file and twelve gold queries are on the branch (`builds/human/mapping.json`, `builds/human/queries/`).

### LLM-generated, round 2 (`owl/llm/`)

One file pair per round 2 build whose `extension.ttl` parses, copied from `builds/<builder>/extension.ttl`. Their instance data is in `builds/<builder>/tdb_data.ttl`.

| Builder | Files here | Status in the experiment |
|---|---|---|
| `qwen3.5-27b-r2-s1`, `-s2`, `-s3` | `.ttl` and `.owl` | passed the feedback loop |
| `qwen3.5-9b-r2-s1`, `-s3` | `.ttl` and `.owl` | passed the feedback loop |
| `qwen3.5-9b-r2-s2` | `.ttl` and `.owl` | failed after 5 attempts: the ontology parses, the build does not load |
| `qwen3.5-4b-r2-s1`, `-s2` | `.ttl` and `.owl` | passed the feedback loop |
| `qwen3.5-4b-r2-s3` | `.ttl` and `.owl` | failed after 5 attempts: the ontology parses, the build does not load |
| `qwen3.5-2b-r2-s2`, `-s3` | `.ttl` only | failed after 5 attempts: the Turtle has a syntax error, so it cannot be converted |
| `qwen3.5-2b-r2-s1` | none | failed after 5 attempts: no ontology file was produced |

Scores for every round 2 build are in `results/RESULTS_r2.md`.

## Paper

The revised paper is not in the repo yet. The only paper file is the two-page proposal at the repo root (`Human_Engineered_versus_LLM_Generated_Ontologies_as_LLM_Context_over_the_Open_Knowledge_Network (2).pdf`). `prompts/paper_writing.md` is the Claude Code prompt for writing the revision; it asks for the compiled PDF and its source to be placed in `submission/paper/`.

## Figures

Diagrams of these ontologies are in `figures_new/human_build/`, `figures_new/human_build_sairaj/` and `figures_new/qwen_builds/` (PDF, SVG, draw.io).
