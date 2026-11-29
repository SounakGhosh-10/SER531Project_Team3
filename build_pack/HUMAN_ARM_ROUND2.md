# Human build, round 2: instructions for Jason, Sairaj and Aarchi

This is the human side of Deliverable 3 (due Sunday 6 December 2026). In round 1 Jason and Sairaj each built half of the ontology for six questions, and the halves were never merged. Round 2 produces **one** human ontology for **twelve** questions, and the gold SPARQL query for each question. This ontology is the reference for the project: the answers its queries return are the ground truth that the Qwen-built graphs are scored against.

## What you hand in

One folder, `builds/human/`, on one branch, `human-build-v2`:

| File | Owner | What it is |
|---|---|---|
| `extension.ttl` | Jason | The merged ontology |
| `mapping.json` | Sairaj | The merged mapping |
| `alignment.md` | Aarchi | The links to an upper-level ontology, with one line of reasoning each |
| `queries/<ID>.rq` | all three | One gold SPARQL query per question, twelve files |
| `notes.md` | Aarchi compiles | Times, who did what, the frontier model used, design decisions |
| `transcript/` | each of you | The full chat transcript of any frontier model you used |

## The twelve questions

They are in [competency_questions.md](competency_questions.md), with every term defined. Six are from round 1 (S1, T1, T2, T3, B1, B2) and six are new (S2, S3, T4, B3, B4, B5).

None of the six new questions needs a new class or property beyond the merged design below. T4, B4 and B5 use the scale, process, compound and removal value you already model. S2, S3 and B3 use SAWGraph data that exists already.

## The merged design (one name per concept)

Use these names. They are Sairaj's round 1 names, plus `removalRaw` from Jason's build.

| Term | Kind | Notes |
|---|---|---|
| `RemovalResult` | class | one node per TDB row (Jason's `TreatmentResult`) |
| `TreatmentProcess` | class | one node per process name |
| `Study` | class | one node per reference number |
| `Scale` | class | four individuals: `BenchScale`, `PilotScale`, `FullScale`, `OtherScale` |
| `ofSubstance` | object property | result to substance (Jason's `hasSubstance`) |
| `usedProcess` | object property | result to process (Jason's `hasTreatmentProcess`) |
| `fromStudy` | object property | result to study |
| `hasScale` | object property | result to scale individual |
| `removalValue` | datatype property, decimal | on the result |
| `removalQualifier`, `removalType`, `removalRaw`, `waterType` | datatype properties, string | on the result |
| `author` (string), `year` (gYear) | datatype properties | on the study |
| `dcterms:identifier` | reused | the study's reference number |
| `coso:Substance` | reused class | the type of the substance node |

Ontology IRI `http://w3id.org/sawgraph-tdb/human`, namespace `http://w3id.org/sawgraph-tdb/human#`, builder id `human`.

## Who does what

### Jason: the ontology file (`extension.ttl`) and questions T3, B1, B2, B5

1. Start from Sairaj's round 1 file: `git show origin/human-build-sairaj:builds/human/extension.ttl > builds/human/extension.ttl`. Open it in Protégé.
2. Add the datatype property `removalRaw`.
3. Delete the unused class named `TreatmentProcess,_Study,_Scale`.
4. Give every class, property and individual an `rdfs:label` and an `rdfs:comment`. The four Scale individuals need the labels "Bench", "Pilot", "Full" and "Other: Described in the Comments Field", which are the TDB's own cell values.
5. Give every property a domain and a range, following the table above.
6. Add the upper-level links that Aarchi lists in `alignment.md`.
7. Run HermiT (Reasoner, HermiT, Start reasoner) and fix anything it reports. Save as Turtle.
8. Write the gold queries for T3, B1, B2 and B5.

### Sairaj: the mapping (`mapping.json`), the loader and questions S1, T1, T2, T4

1. Start from your round 1 mapping: `git show origin/human-build-sairaj:builds/human/mapping.json > builds/human/mapping.json`.
2. Give the substance node a label, `"label": "{form_of_contaminant}"`, as Jason's round 1 mapping did. Without it the isomer compounds have no name, which is why T3 lost four answers in round 1.
3. Add `removal_raw` as a value on the result, with the property `ext:removalRaw`.
4. Add the scale value "Other: Described in the Comments Field" to the scale map if it is not there, so no scale cell is skipped.
5. Run `python loader/load_tdb.py builds/human --check` until it reports no errors, then `python loader/load_tdb.py builds/human`.
6. Read `builds/human/load_report.json`. The targets are no entry in `cells_not_in_map` or `cells_failed_datatype`, and only `row_id` in `columns_unused`.
7. Write the gold queries for S1, T1, T2 and T4.

### Aarchi: the upper-level alignment, the notes and questions S2, S3, B3, B4

1. Write `alignment.md`. Deliverable 3 requires that the ontology "connects to an upper-level pre-existing ontology such as Schema.org or WikiData or Google Data Commons". Use Schema.org for our own classes. A starting list for you to check and change:
   - `Study` is a subclass of `schema:ScholarlyArticle`
   - `RemovalResult` is a subclass of `schema:Observation`
   - `removalValue` is a subproperty of `schema:value`
   - `author` is a subproperty of `schema:author`, and `year` of `schema:datePublished`
   - `coso:Substance` corresponds to `schema:ChemicalSubstance`

   Also record that the towns and counties in SAWGraph are already Google Data Commons places (`https://datacommons.org/browser/geoId/...`), which is a second, existing link.
2. Give the list to Jason for step 6 of his part.
3. Write the gold queries for S2, S3, B3 and B4. S3 and B3 need SAWGraph's facility and stream data, which Sounak is adding to the base graph. Write S2 and B4 first.
4. Compile `notes.md` from all three of you.

## Gold queries

- One file per question, `builds/human/queries/S1.rq` to `B5.rq`.
- Start each file with three comment lines: the question, the data sources it uses (SAWGraph, TDB or both), and one sentence on what the integration makes possible. Deliverable 3 asks for exactly this for the cross-source queries (B1 to B5).
- Follow the definitions in [competency_questions.md](competency_questions.md) to the letter. If a definition is unclear or looks wrong, tell Sounak and do not work around it, because the Qwen graphs are scored with the same definitions.
- TDB-only queries (T1 to T4) can be tested on `builds/human/tdb_data.ttl` alone. The others need the SAWGraph base graph too.

### Running queries in Fuseki

1. Download Apache Jena Fuseki from jena.apache.org and unpack it.
2. Get the base graph file `maine_base.nt.gz` from Sounak (51 MB, not in git).
3. Start the server with everything loaded:
   ```
   fuseki-server --file=maine_base.nt.gz --file=builds/human/extension.ttl --file=builds/human/tdb_data.ttl --file=ontologies/contaminoso__v1__contaminoso_core.ttl /pfas
   ```
   If your version accepts only one `--file`, start it with `--mem /pfas` and upload the four files on the dataset's "add data" page.
4. Open `http://localhost:3030`, choose the `pfas` dataset, and run your query on the query page.

## Rules

- **Inputs.** For the ontology and the mapping, use only the files in [README.md](README.md). No TDB website and no SAWGraph endpoints. The Qwen models get exactly these files.
- **Frontier model.** You may use one, as in round 1. Give it only the build pack files, save the full transcript in `builds/human/transcript/`, and name the model and version in `notes.md`. The final report must disclose every use of AI, so this record is required, not optional.
- **Your ideas, your review.** A model may draft, but each of you decides the design and checks every line you hand in.
- **Round 1 results.** You have all seen the round 1 scores, so this build is not blind. That is accepted, because this ontology is now the reference and not a contestant. Do not open the round 2 Qwen builds (`builds/qwen3.5-*-r2-*`) before you hand in.
- **Times.** Write down when you start and finish each sitting.

## Steps and dates

Suggested dates, so that the experiment can still run before the deadline:

| By | What |
|---|---|
| Mon 30 Nov | Aarchi sends the alignment list to Jason. Jason and Sairaj have first versions of the ontology and mapping. |
| Tue 1 Dec | `load_tdb.py` runs clean, HermiT reports no problem, and `extension.ttl`, `mapping.json` and `alignment.md` are pushed. |
| Thu 3 Dec | All twelve gold queries are pushed, with `notes.md` and the transcripts. |

Setup and hand-in:

```
git clone -b d3-round2 https://github.com/SounakGhosh-10/SER531Project_Team3
cd SER531Project_Team3
git checkout -b human-build-v2
pip install rdflib
mkdir -p builds/human/queries builds/human/transcript
# ... work ...
git add builds/human
git commit -m "Human build, round 2"
git push -u origin human-build-v2
```

All three of you push to the same branch, so pull before you push (`git pull --rebase origin human-build-v2`).
