# Sol prompt: Qwen3.5 build runs

## Before you paste it (about 10 minutes, once)

Do everything on a compute node. Never run Claude Code on the login node.

```bash
ssh sol
tmux new -s slm
# Claude Code only coordinates, so this node needs no GPU. The GPU work goes through sbatch.
interactive -p public -A grp_bshettah -c 8 --mem=32G -t 0-12:00
hostname                                   # must NOT be sol-login*
cd /scratch/$USER
gh auth status || gh auth login            # the repo is private
git clone -b sawgraph-kg-check https://github.com/SounakGhosh-10/SER531Project_Team3
cd SER531Project_Team3
claude
```

- If `interactive` rejects `-A`, drop that flag. The prompt checks the account itself.
- Detach with Ctrl-b then d. Reattach later with `ssh sol` and `tmux attach -t slm`.
- Paste everything below the line into Claude Code.

---

You are running the small-language-model (SLM) side of a SER 531 (ASU) experiment on ASU's Sol cluster. Four Qwen3.5 models (2B, 4B, 9B and 27B) each build the same ontology extension and mapping file that a human team builds by hand. Your job is to:

1. run the models
2. check their output mechanically and feed errors back to them
3. load every build
4. score every build on validity, accuracy and LLM traversability
5. push the results

The deadline is Friday, 13 November 2026. Get the 2B, 4B and 9B results in early, then 27B.

## Rules (the experiment depends on these)

1. **You oversee. You do not build.** Never write, fix, complete or hint at ontology or mapping content for a model, and never edit a model's files. A model gets exactly two things: the input package, and validator output pasted unchanged into the feedback template below. If you help a model, the results measure you instead of it.
2. **Identical inputs.** One script assembles the prompt from `build_pack/` and the three ContaminOSO files. The only per-model change is the builder id in place of `<builder>`.
3. **Identical settings for every run:**
   - thinking mode on
   - the same `max_tokens`
   - sampling parameters from each model's own `generation_config.json`
   - seeds 1, 2 and 3
   - full precision (bf16) for every model, with no quantization
4. **Log everything:**
   - every prompt, raw response (thinking included) and piece of feedback
   - token counts and timings
   - model repo id and commit hash
   - vLLM version and GPU type
5. **Leave the human side alone:**
   - Don't write to `builds/human/`, the `human-build` branch, `main` or `sawgraph-kg-check`.
   - Work on a new branch, `slm-builds`.
   - Read the human build only to evaluate it, once it has been pushed.
6. **Use the cluster properly.** Do no heavy work on a login node. Inference runs only inside sbatch jobs under account `grp_bshettah`.
7. **Stop rather than redesign.** If something can't be done as specified, write it in `PROGRESS.md` and tell the user. Don't work around the design, for example by quantizing, swapping a model, or changing the prompt or the number of attempts. Examples: the account is rejected, or a model won't fit in bf16 on any GPU you can get.

## Read first

- `README.md` and `KNOWLEDGE_GRAPHS.md`: the data and its known gaps.
- `build_pack/README.md` and every file it lists. This is the task the models get.
- `build_pack/HUMAN_ARM.md`: what the human team does. The comparison relies on both sides getting the same inputs.
- `loader/load_tdb.py`: the shared loader and validator. Every build goes through it.
- `make_build_pack.py`: how the package was made.

**Builder ids:** `human`, plus `qwen3.5-<size>-s<seed>` for each size in 2b, 4b, 9b and 27b and each seed in 1, 2 and 3. That's 12 model builds. Each build lives in `builds/<builder>/`.

## Step 0: environment

1. Run `hostname` and confirm it isn't `sol-login*`.
2. Confirm the account and see what GPUs are available:
   - Run `sacctmgr -nP show assoc user=$USER format=account,partition,qos` and confirm that `grp_bshettah` is listed.
   - Run `sinfo -o "%P %G %l %D %t"` to see the GPU types and time limits on `public`.
3. Create the branch: `git checkout -b slm-builds`. Start `PROGRESS.md` at the repo root and keep it current through the night: what's done, job ids, decisions and problems. A fresh session must be able to resume from it.
4. Put everything heavy in `/scratch/$USER`:
   - `export HF_HOME=/scratch/$USER/hf_cache`
   - create a venv in `/scratch/$USER/venvs/slm`
   - check `module avail` for Python, CUDA, Java and mamba
5. Install the software:
   - **vLLM:** a release that supports Qwen3.5. Check https://recipes.vllm.ai/Qwen/Qwen3.5-27B and the model cards for the minimum version and any flags. The models are vision-language; serve them text-only if the recipe gives a way.
   - **Python packages:** `rdflib`, `pyoxigraph`, `owlready2`, `networkx` and `requests`.
   - **Java 11 or newer**, needed by owlready2's bundled HermiT reasoner. The human team uses HermiT in Protégé, so both sides use the same reasoner. Get Java from `module load` or install `openjdk` with mamba.
6. Find and pin the models:
   - Find the exact Hugging Face repo ids for Qwen3.5 2B, 4B, 9B and 27B, expected to be `Qwen/Qwen3.5-2B` and so on.
   - Use the post-trained (instruct) checkpoints, not `-Base`.
   - Record each commit hash.
   - Download all four into `HF_HOME` from this node or a CPU job.
7. Find the thinking switch. Read each model card for how to turn thinking on (expected `chat_template_kwargs: {"enable_thinking": true}`) and for its recommended context length.
8. Decide about OOPS! once, for all builds:
   - Send a tiny ontology to the OOPS! REST service (`https://oops.linkeddata.es/rest`).
   - If it answers, its **critical** pitfalls are part of the feedback loop for every build.
   - If it doesn't, leave it out of the loop for every build and run it after the loop.
   - Write the decision in `PROGRESS.md` before any build starts.

## Step 1: shared base graph (identical for every builder)

All builders extend the same SAWGraph data, so build it once as RDF.
- **Source:** `https://apps.okn.us/sawgraph/sparql`, in SAWGraph's own vocabulary. Do **not** reconstruct it from the CSVs in `sawgraph_dump/`.
- **Scope:** the same as `sawgraph_dump/`, meaning EGAD plus WQP Maine points. Reuse the scoping patterns in `sawgraph_pull.py`.
- **Content:** only what the six questions need:

| Node | Triples |
|---|---|
| Observations | `rdf:type`, `coso:ofDSSToxSubstance`, `coso:analyzedSample`, `coso:observedAtSamplePoint`, `coso:hasResult` |
| Results | `coso:measurementValue`, `coso:measurementUnit` |
| Samples | `rdf:type`, `coso:sampleOfMaterialType`, `coso:fromSamplePoint` |
| Sample points | `rdf:type`, `coso:ofFeatureType`, `kwg:sfWithin` (Data Commons town geoIds only), `rdfs:label` |
| Substances | `rdf:type`, `rdfs:label`, `skos:altLabel`, `dsstox:hasCASRN` |

- **Counties:** "in Cumberland County" is defined by the town geoId prefix `23005`, so no county triples are needed.
- **QLever limits** (from the earlier pull):
  - `CONSTRUCT` with `OPTIONAL` blocks fails with "Tried to allocate … MB". Use one simple triple pattern per query and split by predicate, and by source or ID range if needed.
  - Send `Accept-Encoding: gzip`.
- **Output:** write `base/maine_base.nt.gz` and `base/README.md`. The README lists the queries, the triple counts per predicate, the file's sha256 and its path on Sol.
- **Check the counts** against `sawgraph_dump/`: 835,598 observations, 63,815 samples and 10,395 sample points. Explain any difference in `PROGRESS.md`.
- **Keep the base graph file out of git**, since it can exceed GitHub's 100 MB limit.

## Step 2: build driver (`slm/`)

### `slm/make_prompt.py`

**System message** (fixed): `You are an ontology engineer.`

**User message:**
1. A one-line header: `Your builder id is <builder>.`
2. Each of these files, in this order, under a heading `### <path>` and inside a fenced block:
   - `build_pack/README.md`
   - `build_pack/competency_questions.md`
   - `build_pack/tdb_schema.md`
   - `build_pack/tdb_sample_rows.csv`
   - `build_pack/substance_crosswalk.csv`
   - `build_pack/sawgraph_example.ttl`
   - `ontologies/contaminoso__v1__contaminoso_core.ttl`
   - `ontologies/contaminoso__v1__contaminoso_dsstox_ext.ttl`
   - `ontologies/contaminoso__v1__contaminoso_materialSample_ext.ttl`
   - `build_pack/mapping_format.md`
   - `build_pack/mapping_template.json`
3. Every `<builder>` replaced by the builder id.
4. This closing instruction:

   > Return exactly two fenced code blocks: first a ```turtle block containing the complete extension.ttl, then a ```json block containing the complete mapping.json.

**Logging:** save the assembled prompt as `builds/<builder>/log/prompt.txt`, and record its token count under each model's tokenizer.

### `slm/run_build.py <builder>`

The server is started by the job; see Step 3. For each builder:

1. **Generate.** Use vLLM's OpenAI-compatible server and chat completions:
   - thinking on
   - `max_tokens` 32768
   - sampling parameters from `generation_config.json`
   - `seed` set to the run's seed
   - `--max-model-len` 65536, unless the model card says that's too much
2. **Parse.** Separate the thinking from the answer, then take the last ```turtle block and the last ```json block. Write them to `builds/<builder>/extension.ttl` and `mapping.json`.
3. **Validate**, collecting every error:
   1. **Both blocks present.** If one is missing, the error is `Your answer must contain a turtle block and a json block.`
   2. **Loader check.** Run `python loader/load_tdb.py builds/<builder> --check`. Its `ERROR` lines are the errors, unchanged.
   3. **Load and reason** (only if 1 and 2 pass):
      - Run the full load.
      - Run HermiT (owlready2) on `extension.ttl`, the three ContaminOSO files and `tdb_data.ttl`.
      - If the full data takes more than 10 minutes, decide once to use only the triples of a fixed 200-row sample (seed 531, using `row_nodes.json`) for every build. Record that decision.
      - An inconsistency becomes one error line containing the reasoner's explanation.
   4. **OOPS!** critical pitfalls, only if Step 0 put OOPS! in the loop.
4. **Feed back.** If there are errors, send this, and nothing else, as the next user turn:

   > The files you returned have these problems:
   >
   > {errors, one per line, unchanged}
   >
   > Fix them and return both complete files again, as two fenced code blocks (turtle first, then json).

   Keep the conversation history as: prompt, previous answers with their thinking removed, then each feedback turn.
5. **Stop** at the first attempt that passes, or after 5 attempts (the first answer plus 4 repairs). Keep the last attempt's files either way.
6. **Log the run:**
   - `builds/<builder>/log/attempt_<k>_response.txt`, `attempt_<k>_thinking.txt` and `attempt_<k>_feedback.txt`
   - `builds/<builder>/run.json`, containing:
     - model id and commit hash
     - vLLM version and GPU type
     - sampling parameters and seed
     - for each attempt: prompt tokens, output tokens, seconds and stage results
     - final status: `passed` or `failed_after_5`

## Step 3: jobs

1. **Job scripts.** Write one sbatch script per model in `slm/jobs/`. Each script:
   - starts `vllm serve`
   - waits for `/health`
   - runs the three seeds (running them concurrently is fine)
   - stops the server

   Use `-A grp_bshettah -p public` and write logs to `slm/jobs/logs/`.
2. **GPUs**, all at bf16:
   - **2B, 4B and 9B:** one GPU with at least 40 GB.
   - **27B:** one 80 GB A100 or H100. If none starts within a reasonable time, use two GPUs with tensor parallel 2.
3. **Order.** Submit 2B, 4B and 9B at once, and 27B as soon as its weights are ready. Use about 4 hours of walltime for each small model and 6 hours for 27B.
4. **Watch the jobs** with `squeue --me`. If a job fails, fix the infrastructure (never the prompt or the template), resubmit, and note it in `PROGRESS.md`.

## Step 4: load and evaluate (`slm/evaluate.py <builder>`)

**When to run it:**
- for every model build, including ones that failed after 5 attempts (score what loads and mark the rest unloadable)
- for `human`, once `origin/human-build` contains `builds/human/`: check that branch out in a separate worktree so nothing human-made is committed on `slm-builds`, then evaluate `builds/human` from there:
  ```
  git fetch origin human-build
  git worktree add /scratch/$USER/human-build origin/human-build
  ```
- if the human build isn't there yet, give the exact command for it in `RESULTS.md`

**Setup:**
- For each builder, load the base graph, the three ContaminOSO files, `extension.ttl` and `tdb_data.ttl` into a pyoxigraph store.
- Compute every expected value from `loader/tdb_pfas.csv`, `build_pack/substance_crosswalk.csv` and the base graph, never from a build.
- There are no gold answers yet. The metrics below don't need them.

### A. Valid

- parses (yes/no) and the number of loader errors
- consistent under HermiT (yes/no)
- OOPS! pitfalls by severity
- attempts used (models only)
- new classes, object properties, datatype properties and individuals declared, and the number of ContaminOSO terms reused

### B. Accurate (fidelity to the source rows)

- **Sample:** 200 TDB rows drawn with seed 531, the same rows for every build.
- **Per row:** collect the row's nodes from `row_nodes.json` plus everything within 2 hops of them in the TDB data. Then check whether each of these 5 source facts can be recovered:
  - **compound:** one of the form's crosswalk IRIs, or a literal or label equal to `form_of_contaminant`
  - **process:** a literal or label equal to `treatmentProcess`
  - **removal value:** a numeric literal equal to `removal_value`, for rows that have one
  - **scale** and **water:** a literal, a label, or a mapped individual's label equal to the cell
- **Report:** recall per fact and overall.
- **From `load_report.json`:** `columns_unused`, `cells_failed_datatype` and `cells_not_in_map`.
- **Mis-assignment:** the loader writes only cell values, so made-up facts can't occur. Mis-assignment shows up two ways, and both should be counted:
  - two different source columns mapped to the same property
  - a column mapped to a property whose `rdfs:range` doesn't fit the column's values

### C. LLM-traversable

**Paths per question.** Treat the combined graph as undirected, with literals as nodes. For each question:
- find the shortest path from its starting nodes to each expected answer, up to 6 hops
- report the share of answers reached and the median number of hops
- an answer counts as reached at a literal, or at a node whose label or IRI is the expected value

| Question | Start | Expected answers |
|---|---|---|
| S1 | Cumberland town nodes (geoId prefix 23005) | Private wells with PFOS above 4.0 ng/L |
| T1 | PFOS: its crosswalk IRIs, or a node labelled `PFOS` | Processes with a non-empty `removal_raw` for PFOS |
| T2 | PFOA | The maximum `removal_value` for PFOA, Ion Exchange, Full, and its `reference_number` |
| T3 | The node or literal for "Granular Activated Carbon" | The forms with Full + Ground Water rows |
| B1 | The S1 wells | Processes with a Full-scale PFOS row where `removal_value` ≥ 90 |
| B2 | Each substance detected in Maine groundwater that does have TDB rows | Any TDB node made from a row with its form (report the share connected) |

S1 is a control: every builder should score the same. If one doesn't, the loading is broken.

**Labels:**
- share of new classes and properties with an `rdfs:label`
- share of those with an `rdfs:comment`
- share of TDB data nodes with an `rdfs:label`

**Join:** the share of TDB rows whose compound has crosswalk IRIs and is actually linked to them, rather than to a separate new node.

### Output

- `results/metrics/<builder>.json` for each builder.
- `results/RESULTS.md`, containing:
  - one table with a row for `human` and a row per model size (median of the 3 seeds, with the range)
  - one column per metric above
  - a second table with every individual run
  - for each model, its notable failures, with paths to the log files
- Report the numbers without drawing conclusions about the research questions.

## Step 5: hand off

- **Commit:** `slm/`, `builds/qwen*/` (with logs), `base/README.md`, `results/` and `PROGRESS.md`. Leave out the base graph file and any model weights.
- **Push** to `origin slm-builds`. Don't open a pull request and don't merge.
- **Final message to the user:**
  - the summary table
  - what failed and why
  - anything not done, and what it would take
