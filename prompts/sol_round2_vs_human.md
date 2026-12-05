Change of plan for round 2, same standing rules (commit and push to origin slm-builds-r2 without asking, no pull request, no merge, delete nothing, never edit a build's files, no writes to builds/human/ or to the human branches, main or d3-round2, inference and heavy work only in sbatch jobs under grp_bshettah).

The human build (human-build-v2) is no longer a contestant. It is the ground truth. Every Qwen build that loads (round 2 and round 1 ids) is compared against it in three ways:
  A. Alignment: how close the build's ontology is to the human one.
  B. Rewritten gold query: can the build's graph answer each question at all.
  C. LLM answerer: can a model that only sees the ontology get the right answer out of the graph. The human graph is run here too, as the control.
Everything must be finished and pushed today, Saturday 5 December. Deliverable 3 is due Sunday 6 December. Commit and push after each step. Report numbers only and draw no conclusions about the research questions.

Decision on the round 1 OOPS! zeros: yes, change qwen3.5-9b-s1, qwen3.5-9b-s3 and qwen3.5-27b-s3 to n/a in results/RESULTS.md and in the table in prompts/paper_writing.md, recompute the 9B and 27B medians without them, and add one line saying why. This is my go-ahead to edit those two round 1 files for this only.

Step 0. Start the slow part first. Download the answerer model google/gemma-4-31B-it into the same HF_HOME as the Qwen models, pin its commit, and record it in a new file slm/answerers.json together with Qwen/Qwen3.5-27B at its already pinned commit. Check that vLLM 0.33.0 serves Gemma text-only in bfloat16 with no quantization; use the two-GPU job file from round 1 (qwen3.5-27b-tp2.sbatch) as the template, since the vLLM recipe for this model uses two A100s. If the download needs a licence step or a token you do not have, tell me at once and carry on with the Qwen answerer. If the 31B model cannot be served after two attempts, use google/gemma-4-26B-A4B-it on one A100 and say so.

Step 1. Present the human build as the reference. In results/RESULTS_r2.md, take the human row out of the tables that rank or summarise builds and put it in its own section, "Reference build (ground truth)", with the checks that show it is fit to be one. Keep results/metrics_r2/human.json.

Step 2. Ground-truth answers. Load the human combined graph the way slm/evaluate.py does into pyoxigraph and run the twelve gold queries from the human-build-v2 worktree unchanged. Use pyoxigraph, not rdflib (rdflib returns nothing for T2 because of how it matches xsd:string literals). Write each result set to results/gold_r2/<ID>.csv. Compare each with the value evaluate.py computes independently (the "expected" block of human.json) and list every agreement and difference in results/gold_r2/README.md. Known points: T2 returns the same row twice; B3.rq has a comment asking to check the IRI of NAICS code 322; B5 should return nothing. Do not edit the query files. If one fails or contradicts build_pack/competency_questions.md, write a corrected version to results/gold_r2/proposed/<ID>.rq with a one-line reason for its owner, and say which file you used as ground truth.
Then write slm/answer_keys.json once, before anything is scored: for each question, the answer columns and how answers are compared by value (shared SAWGraph and DSSTox IRIs as they are, TDB-side things by label or reference number, numbers by value, never by a build's own IRI or by datatype). The same key is used in B and C and is not changed afterwards.

Step 3. Queue the answerer jobs (method C) as soon as Step 2 is done, then go on to Step 4 while they run.
- Graphs: the human graph and every Qwen build that loads. Questions: all twelve. Answerers: Gemma (primary) and Qwen3.5-27B (second). Seeds 1, 2, 3. One job per answerer.
- Prompt, identical for every graph apart from the build part. Shared part: the question, the definitions from build_pack/competency_questions.md, build_pack/sawgraph_example.ttl, the prefix list, and the answer columns from slm/answer_keys.json. Build part: that build's extension.ttl, and the loaded triples of the same three TDB rows for every graph, taken from its tdb_data.ttl. Nothing else: no mapping.json, no gold query, no gold answer, no results.
- Task for the model: return one SPARQL SELECT query in a fenced block that answers the question over this graph with exactly those columns.
- Attempts: at most three per run. The only feedback is a parser error, pasted unchanged. No feedback on empty or wrong results. Check syntax with a parser inside the GPU job, without the graph.
- Settings: thinking on, one max_tokens value for both answerers, each model's own recommended sampling (Gemma: temperature 1.0, top_p 0.95, top_k 64; Qwen: the values in slm/config.json). Log every prompt, raw response and token count as the build runs did.
- Execution: a CPU job loads each graph once and runs the final query of every run, with one timeout for all (state it). A timeout or an execution error counts as no answer.
- Scoring against results/gold_r2 with the answer keys: exact match of the answer set, and precision, recall and F1. If gold and result are both empty the score is 1; if exactly one is empty it is 0.
- Write results/answerer_r2/<answerer>/<graph>/<ID>_s<seed>.json and the queries next to them.

Step 4. Method B, rewritten gold queries, for each loading Qwen build and each of T1 to T4 and B1 to B5. S1 to S3 use only the base graph: run them once and note that they are the same for every build.
- Write slm/port_query.py so the rewriting is done by code where possible: a human term is replaced by the build's term that carries the same TDB column or the same link between node kinds, read from the two mapping.json files. Nothing else in the query changes.
- Positive control first: porting human to human must reproduce every gold answer. If it does not, fix the script before touching a build.
- Where the script cannot port a query because the build's structure differs, you may write the query by hand under the same rule. Mark it "manual" and list it in results/sparql_r2/REVIEW.md for a team member to check. Do not look at the gold answers while writing it, do not hard-code answer values, and do not rescue a build with a different column or with string parsing.
- One final query per build and question. Label each: "expressible", "one property short" (name it), or "not expressible" (name the missing column or link). A question that cannot be expressed scores 0 and stays in the count.
- Score exactly as in Step 3. Save queries to results/sparql_r2/<builder>/<ID>.rq and numbers to results/vs_human_r2/<builder>.json.

Step 5. Method A, alignment, for each loading Qwen build. With the same column correspondence: recall is the share of human classes and properties that have a counterpart in the build, precision is the share of the build's classes and properties that have a counterpart in the human build, F1 combines them. Also report agreement on kind, datatype and node structure for the matched terms, and whether the build has any link to an upper-level ontology. For graph content, reuse the existing recall and join metrics and say that the human build scores 1 on both.

Step 6. results/COMPARISON_r2.md. The human build is the reference line in A and B and a measured row in C. Tables:
- A: one row per build, plus median and range per model size.
- B: builds as rows, the nine questions as columns, with the expressibility label and the score; then per build the number of questions answered exactly (out of 9 and out of 12), mean precision, recall and F1, and the number expressible.
- C: per answerer, graphs as rows and the twelve questions as columns, each cell the number of seeds with an exact match (0 to 3) and the mean F1; then per graph the totals.
- Report B5 separately everywhere, because its ground-truth answer is empty.
- Mark every question the answerer fails on the human graph in all three seeds as "too hard for this answerer".
- One table that puts B and C side by side per build and question, so a graph that can answer a question (B) but that the answerer cannot use (C) is visible.
- For the Qwen answerer, show its scores on the 27B builds next to Gemma's scores on the same builds.
- List the builds that never loaded as "no graph to compare". Give counts, not only percentages, and no significance tests.

Step 7. results/KG_STATS_r2.md for the human combined graph: total triples and triples per part, numbers of classes, object properties, datatype properties and individuals in the extension, instances per class, and how many TDB substances join to a SAWGraph substance that has observations.

Step 8. Add the round 2 ontologies to submission/owl/ in the form round 1 used, without removing round 1 files. Write results/AI_USE_r2.md listing every file you wrote in this session and the one before it, and which queries were ported by script and which by hand. Save the Deliverable 3 text at the end of this message as docs/deliverable3_requirements.md, unchanged, and write docs/deliverable3_checklist.md: each requirement, whether the repo covers it, and the file that covers it or what is missing. The team has decided not to build a separate UI, so for the UI and demonstration video items, list what exists that could stand in (for example the gold queries run in a SPARQL query page) and mark them as open.

If time runs short: Steps 2, 3 and 4 come first, with the 27B round 2 builds before 9B, 4B and the round 1 builds. B3 stays reported both ways in RESULTS_r2.md.

Update PROGRESS.md as you go, including job ids. Final message: where the ground truth agrees and disagrees with the evaluator, the tables of A, B and C, what could not be done and what it would take.

===== Deliverable 3 assignment text =====

Deliverable 3 – Implementation & Final Report (due on Dec 6) – 60 points

Include the completed ontology and integrated KG, implementation details, KG statistics, SPARQL queries, application and use-case demonstrations, LLM experiment and evaluation, overall application evaluation, limitations, conclusions, references, source code, and demonstration video.

Continue to add to your report from deliverable 2. During this phase, you should complete the implementation of the project.

Required components in the submission report:
- Keep previous items: Title, Abstract, Introduction, Problem Definition, Related work, High-level design, etc. You can edit them if needed.
  - Make sure to include use cases (from a end-user perspective) in the problem definition.
- You can update Problem Definition, Data Collection & Processing, and Ontology design as needed based on changes that have happened to your project (ontology design should include a visual of the ontology).
  - Make sure to include a visualization of your ontology design. It should be clear and readable (adjust font size of labels). If needed, you can have the diagram span across the 2 columns to use entire width of the page.
- Make sure your ontology connects to an upper-level pre-existing ontology such as Schema.org or WikiData or Google Data Commons.
- Describe and present implementation details in the section titled Implementation (include details of your algorithms, data generation & mapping, construction of front-end application, etc.).
- Include a section on Querying with details of SPARQL queries, additional rules added, etc.
  - Include at least five substantive SPARQL queries that require information from multiple integrated data sources. For each query, identify the contributing data sources and explain how integration enables the query.
- Include UI design for the app (with some screenshots), and describe different use cases for testing. Based on your application provide a good number of examples that show queries and their outputs.
  - Make sure to include UI screenshots showing how user queries the KG
- Describe how you are evaluating your application (experimental setup if applicable or a case study) and results.
  - For e.g., you can compare features of your application with an existing application
- Feel free to add any other sections as you see fit.
- Discuss challenges/limitations and future work.
- Mention roles and responsibilities – showing task assignments among team members.
- Conclusions and References (at least 12) – more than 50% should be academic publications.
- Acknowledgments: Include a short statement (1–2 paragraphs) that documents the resources you used to complete the work. This statement should include: The use of content generated by artificial intelligence (AI) in the paper (including but not limited to text, figures, images, and code) shall be disclosed in the acknowledgments section. The AI system used shall be identified, and specific sections of the paper that use AI-generated content shall be identified and accompanied by a brief explanation regarding the level at which the AI system was used to generate the content.
- Min pages: 6; there is no upper limit.
- Only pdf format is acceptable. You can download the pdf file from overleaf or you can save the doc/docx file as a pdf. Other formats such as doc/docx/latex/other will not be considered for grading.

Source Code with setup instructions (you can provide link to the Github repository).
