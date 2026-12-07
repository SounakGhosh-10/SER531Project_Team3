# Deliverable 3 checklist

**Update of 6 December 2026.** This checklist describes the repo as it was on 5 December. Since then the setup section of the top-level `README.md` was written and a user interface was built: the graph browser in `app/` (see `app/README.md`). The statements below that there is no front end and no user interface are no longer true.

Each requirement of `docs/deliverable3_requirements.md` (due Sunday 6 December 2026), whether the repo covers it on the `slm-builds-r2` branch, and the file that covers it or what is missing. Written on 5 December 2026 by Claude (AI) from the files in the repo; the two human branches (`human-build-v2`, `d3-round2`) were read, not changed.

Status words: **covered** = the material is in the repo; **material only** = the numbers or files exist, the report text does not; **open** = nothing in the repo yet.

## Overall list of the assignment

| Requirement | Status | Where, or what is missing |
|---|---|---|
| Completed ontology | covered | Human ontology of round 2: `builds/human/extension.ttl` on `human-build-v2` (commit `39a55ce`); copies in `submission/owl/human/human-build-v2.ttl` and `.owl`. LLM-generated ontologies: `submission/owl/llm/`. |
| Integrated KG | covered | SAWGraph Maine data `base/maine_base_r2.nt.gz`, ContaminOSO files in `ontologies/`, the human ontology, and the 3,783 TDB rows loaded with the human mapping (`submission/owl/human/human-build-v2_data.ttl`, 40,792 triples). `slm/run_queries.py` loads the four parts into one pyoxigraph store (10,586,467 triples). There is no hosted endpoint; the graph is built from these files. |
| Implementation details | material only | Code: `tdb_pull.py`, `sawgraph_pull.py`, `loader/load_tdb.py`, `make_build_pack.py`, `slm/`. Descriptions: `README.md`, `KNOWLEDGE_GRAPHS.md`, `PROGRESS.md`. The Implementation section of the report is not in the repo. |
| KG statistics | covered | `results/KG_STATS_r2.md` (numbers in `results/kg_stats_r2.json`). |
| SPARQL queries | covered | The twelve gold queries, `builds/human/queries/<ID>.rq` on `human-build-v2`; their results in `results/gold_r2/<ID>.csv`; notes and corrected versions of S3 and B5 for their owners in `results/gold_r2/README.md` and `results/gold_r2/proposed/`. |
| Application and use-case demonstrations | **open** | See "User interface and demonstration" below. |
| LLM experiment and evaluation | covered | Round 1: `results/RESULTS.md`. Round 2: `results/RESULTS_r2.md` (validity, accuracy, traversability of every build) and `results/COMPARISON_r2.md` (every build against the human build: alignment, rewritten gold queries, LLM answerer). |
| Overall application evaluation | material only | The control rows of `results/COMPARISON_r2.md` show how often a language model answers each of the twelve questions correctly on the human KG; `results/gold_r2/README.md` shows the gold queries agree with an independent computation for 12 of 12 questions. The evaluation section of the report is not in the repo. |
| Limitations | material only | `results/COMPARISON_r2.md` ("Limits that apply to every graph alike"), `results/gold_r2/README.md`, `results/RESULTS_r2.md` ("What changed from round 1", OOPS! notes), `PROGRESS.md`. Report text not in the repo. |
| Conclusions, references | **open** | Not in the repo. The result files report numbers only and draw no conclusions. |
| Source code | covered | This repository. |
| Demonstration video | **open** | See below. |

## Required components of the report

| Requirement | Status | Where, or what is missing |
|---|---|---|
| The report as a PDF, at least 6 pages | **open** | The only paper file in the repo is the two-page proposal at the root. `prompts/paper_writing.md` is a prompt for writing the revision (it was written for round 1; it asks for the PDF and source in `submission/paper/`). |
| Previous items kept (title, abstract, introduction, problem definition, related work, high-level design) | **open** | Part of the report. |
| Use cases from an end-user perspective in the problem definition | material only | The twelve competency questions with their definitions: `build_pack/competency_questions.md`. |
| Data collection and processing, updated | material only | `README.md` (the two pulls), `KNOWLEDGE_GRAPHS.md`, `base/README_r2.md`, `loader/load_tdb.py`. |
| Ontology design with a clear visual | **open for round 2** | Diagrams of the round 1 human builds: `figures_new/human_build/`, `figures_new/human_build_sairaj/`. There is no diagram of the round 2 ontology (`human-build-v2`) in this branch. `kg_diagrams_tbox.py` drew the round 1 diagrams and can be run on the new `extension.ttl`. |
| Link to an upper-level ontology (Schema.org, Wikidata or Google Data Commons) | covered | The human ontology of round 2 ties five of its terms to Schema.org (`ext:Study` under `schema:CreativeWork`, `ext:RemovalResult` under `schema:Observation`, `ext:removalValue`, `ext:author`, `ext:year` under `schema:value`, `schema:author`, `schema:datePublished`); reasons in `builds/human/alignment.md` on `human-build-v2`. None of the 15 Qwen ontologies that load does this (`results/COMPARISON_r2.md`, table A). |
| Implementation section (algorithms, data generation and mapping, front-end) | material only | As "Implementation details" above. On 5 December there was no front end; the graph browser in `app/` was added on 6 December. |
| Querying section; at least five substantive queries that need several data sources, each with its sources and how integration enables it | material only | B1 to B5 are the five questions that need both sources (SAWGraph observations and the TDB removal data): queries `B1.rq` to `B5.rq`, results `results/gold_r2/B1.csv` to `B4.csv` and `results/gold_r2/proposed/B5.csv`. S3 and B3 also join SAWGraph's facility, industry and flow-path data. The sentences naming the sources of each query and what the join adds have to be written; `build_pack/competency_questions.md` has the definitions to start from. |
| UI design with screenshots; use cases for testing; examples of queries with outputs; screenshots of a user querying the KG | **open** | See below. Query examples with outputs exist as files. |
| How the application is evaluated, and results | material only | As "LLM experiment" and "Overall application evaluation" above. |
| Challenges, limitations, future work | material only | As "Limitations" above. |
| Roles and responsibilities | **open** | `HUMAN_TODO.md` and `build_pack/HUMAN_ARM_ROUND2.md` list the human team's tasks by owner; the AI's part is in `results/AI_USE_r2.md`. The table for the report has to be written by the team. |
| Conclusions; at least 12 references, more than half academic | **open** | Not in the repo. |
| Acknowledgments with the AI-use statement | material only | `results/AI_USE_r2.md` lists the AI systems, what each produced and which files; round 1 is in `PROGRESS.md`. The one or two paragraphs for the report have to be written from it, and the human team has to add its own use of AI. |
| Source code with setup instructions | partly covered | Repository link; `README.md` and `requirements.txt` cover the two data pulls; how to rerun the experiment on Sol is in `PROGRESS.md`, `prompts/` and the job scripts under `slm/jobs/`. A short "how to rebuild the KG and run the gold queries" section in `README.md` is missing; the command is `python slm/run_queries.py --graph human --queries <folder> --out <folder>` inside a job (`slm/jobs/gold_r2.sbatch`). |

## User interface and demonstration (open)

On 5 December the team had decided not to build a separate user interface. On 6 December it built one after all, the graph browser in `app/`. The assignment asks for a UI design with screenshots of a user querying the KG, and for a demonstration video. Nothing in the repo covers these two items. What exists and could stand in:

| What exists | File | How it could stand in |
|---|---|---|
| The twelve gold queries and their outputs | `builds/human/queries/` on `human-build-v2`, `results/gold_r2/<ID>.csv` | Load the KG into a triple store with a SPARQL query page (for example Apache Jena Fuseki, or a page that sends queries to a pyoxigraph server), paste a gold query, and take a screenshot of the query and its result table. One screenshot per use case: SAWGraph only (S1), TDB only (T1), both sources (B1, B4). Note that `S3.rq` needs the county IRI written in full in pyoxigraph (`results/gold_r2/proposed/S3.rq`). |
| A command-line query runner | `slm/run_queries.py` | A terminal recording of one command that loads the KG, runs the queries and writes the result tables. |
| Question in English, query written by a language model, answer from the KG | `slm/run_answerer.py`, `slm/exec_answers.py`, `results/answerer_r2/<answerer>/human/` | This is the nearest thing to an application in the project: a user question, the SPARQL the model wrote, and the rows the KG returned. The files of one run (`<ID>_s1.rq`, `<ID>_s1.result.csv`, `log/<ID>_s1/prompt.txt`) can be shown side by side as a use-case example. |
| Ontology and graph diagrams | `figures_new/`, `kg_diagrams.py` | Visuals for the design section (round 1 builds; the round 2 ontology still has to be drawn). |

For the video: a screen recording of the first and third rows (a query page answering S1, T1, B1 and B4; then one question going through the answerer) would show the KG being queried. It has to be recorded by the team.
