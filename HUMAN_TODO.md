# To do: the human build

The Qwen3.5 side of the build experiment has run (branch `slm-builds`). The human build is the part still missing. Deliverable date: Friday 13 November 2026.

**Before you hand in, do not open `builds/qwen*`, `results/` or `PROGRESS.md`.** They contain the models' output and scores, and `build_pack/HUMAN_ARM.md` asks the human team to stay out of them until the hand-in. This file contains no model output.

## The six questions the builds are made around

Every Qwen model received these six questions, word for word, as part of its input package, with the task "the combined graph must be able to answer them". The human build is made around the same six. The text is copied from `build_pack/competency_questions.md`; the definitions each question relies on (federal limit, private well, Cumberland County, detected, full scale, study, and so on) are in that file.

| ID | Question | Needs |
|---|---|---|
| S1 | Which private drinking-water wells in Cumberland County had a PFOS result above the federal limit? | SAWGraph |
| T1 | Which treatment processes have reported removal results for PFOS? | TDB |
| T2 | What is the highest percent removal reported for PFOA by ion exchange at full scale, and which study reported it? | TDB |
| T3 | Which PFAS have full-scale granular activated carbon studies on groundwater? | TDB |
| B1 | For private drinking-water wells in Cumberland County with a PFOS result above the federal limit, which treatment processes have a full-scale study reporting at least 90% PFOS removal? | Both |
| B2 | Which PFAS detected in Maine groundwater samples have no treatability study in the TDB? | Both |

S1 uses only SAWGraph data that already exists. It is listed so the set covers the whole graph.

The models received exactly the files listed in `build_pack/README.md` and nothing else: the task, these questions, `tdb_schema.md`, `tdb_sample_rows.csv`, `substance_crosswalk.csv`, `sawgraph_example.ttl`, the three ContaminOSO files, `mapping_format.md` and `mapping_template.json`.

## Build (human team)

The full instructions are in `build_pack/HUMAN_ARM.md`. This is the same list as a checklist.

- [ ] Clone `sawgraph-kg-check`, create the branch `human-build`, install `rdflib` and Protégé 5.6.
- [ ] Write down the start time. The timebox is one working day.
- [ ] Read `build_pack/README.md`, `competency_questions.md`, `tdb_schema.md`, `tdb_sample_rows.csv`, `substance_crosswalk.csv` and `sawgraph_example.ttl`.
- [ ] If you use a frontier model: pick one, give it only the build-pack files, and save the full transcript in `builds/human/transcript/`.
- [ ] Use only the files listed in `build_pack/README.md`. No TDB website, no SAWGraph endpoints, no other data.
- [ ] Build `builds/human/extension.ttl` in Protégé:
  - [ ] ontology IRI `http://w3id.org/sawgraph-tdb/human`, new terms under `http://w3id.org/sawgraph-tdb/human#`
  - [ ] import the three ContaminOSO files from `ontologies/`
  - [ ] run HermiT and fix any inconsistency
  - [ ] save as Turtle
- [ ] Write `builds/human/mapping.json` from `build_pack/mapping_template.json`, following `build_pack/mapping_format.md`.
- [ ] Run `python loader/load_tdb.py builds/human --check` until it reports no errors.
- [ ] Run `python loader/load_tdb.py builds/human` to write `tdb_data.ttl`.
- [ ] Read `builds/human/load_report.json`: `columns_unused`, `cells_failed_datatype`, `cells_not_in_map`.
- [ ] Write `builds/human/notes.md`:
  - [ ] for each of T1, T2, T3, B1 and B2, the path through your classes and properties that answers it
  - [ ] start and finish times
  - [ ] who did what
  - [ ] the frontier model's name and version
  - [ ] the main design decisions
  - [ ] anything you couldn't model
- [ ] Hand in:
  ```
  git add builds/human
  git commit -m "Human build"
  git push -u origin human-build
  ```

## After the hand-in (someone with Sol access, account `grp_bshettah`)

- [ ] Score the human build with the same evaluation the models got:
  ```
  cd /scratch/$USER/SER531Project/SER531Project_Team3     # the slm-builds checkout
  git fetch origin human-build
  git worktree add /scratch/$USER/human-build origin/human-build
  sbatch slm/jobs/evaluate.sbatch human /scratch/$USER/human-build/builds/human
  ```
  The job writes `results/metrics/human.json` and rebuilds `results/RESULTS.md` with the `human` row filled in.
- [ ] Check the S1 control in `results/RESULTS.md`: the `human` row must be the same as every model row. If it isn't, the loading is broken.
- [ ] Commit the new `results/metrics/human.json` and `results/RESULTS.md` on `slm-builds`. Nothing human-made goes on `slm-builds`; the build itself stays on `human-build`.

## Later, not part of the 13 November deliverable

- [ ] Gold answers for the six questions. `results/RESULTS.md` has no gold answers; its metrics do not need them. Read `KNOWLEDGE_GRAPHS.md` before writing gold queries.
- [ ] Question answering over each build, scored against the gold answers.
- [ ] Decide whether `slm-builds` and `human-build` are merged, and into what. No pull request has been opened.
