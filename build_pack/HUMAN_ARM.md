# Human build: instructions for the team

This is the human side of the comparison. Four Qwen3.5 models (2B, 4B, 9B and 27B) do the same task on Sol from the same files. Today's deliverable is the build itself. Question answering and scoring against gold answers come later.

## The job

Do the task in [README.md](README.md) as builder **`human`**. Hand in two files:

- `builds/human/extension.ttl`
- `builds/human/mapping.json`

## Rules that keep the comparison fair

- **Inputs:** use only the files listed in README.md. Don't use the TDB website, the SAWGraph endpoints or any other data. The models get exactly these files and nothing else.
- **Frontier model:** you may use one frontier model, such as Claude or GPT.
  - Pick one and use it for the whole build.
  - Give it only the README.md files.
  - Save the full chat transcript in `builds/human/transcript/`.
- **Don't look at the models' output:** keep out of anything under `builds/qwen*` and the `slm-builds` branch until you've handed in.
- **Timebox:** one working day. Record when you start and finish.

## Suggested split

- **Person A:** the ontology in Protégé.
- **Person B:** `mapping.json` and the loader checks.
- **Together, at the end:** go through each question and name the classes and properties that would answer it.

## Steps

**1. Set up** (about 15 minutes):

```
git clone -b sawgraph-kg-check https://github.com/SounakGhosh-10/SER531Project_Team3
cd SER531Project_Team3
git checkout -b human-build
pip install rdflib
```

Install Protégé 5.6 from protege.stanford.edu if you don't have it.

**2. Read** (about 30 minutes): README.md, competency_questions.md, tdb_schema.md, tdb_sample_rows.csv, substance_crosswalk.csv and sawgraph_example.ttl.

**3. Build the ontology** (Person A):

1. File → New. Set the ontology IRI to `http://w3id.org/sawgraph-tdb/human`.
2. Import the three ContaminOSO files from `ontologies/`: Active ontology tab → Direct imports → **+** → "Import an ontology contained in a local file".
3. Add your classes, object properties and data properties. Add individuals too if you use fixed lists of values.
4. Run the reasoner: Reasoner → HermiT → Start reasoner. Fix any inconsistency it reports.
5. Save: File → Save as → Turtle Syntax → `builds/human/extension.ttl`.

**4. Write the mapping** (Person B):

1. Copy `build_pack/mapping_template.json` to `builds/human/mapping.json`, then replace `<builder>` with `human` everywhere.
2. Fill in the nodes following [mapping_format.md](mapping_format.md).
3. Run `python loader/load_tdb.py builds/human --check` until it reports no errors.
4. Run `python loader/load_tdb.py builds/human` to load the data.
5. Read `builds/human/load_report.json`. Look at `columns_unused`, `cells_failed_datatype` and `cells_not_in_map`.

**5. Check against the questions:** for each of T1–T3, B1 and B2, write in `builds/human/notes.md` the path through your classes and properties that answers it. Running SPARQL in Fuseki is optional today.

**6. Write `builds/human/notes.md`.** Include:

- start and finish times
- who did what
- the frontier model's name and version
- your main design decisions
- anything you couldn't model

**7. Hand in:**

```
git add builds/human
git commit -m "Human build"
git push -u origin human-build
```

The evaluation on Sol picks up `builds/human/` from the `human-build` branch.
