# PROGRESS: Qwen3.5 build runs on Sol

Running log for the SLM side of the build experiment (`prompts/sol_slm_builds.md`). A fresh session should read this file first and resume from "Status".

**The newest work is at the very end of this file: "Round 2, part 2: every Qwen build against the human build" (5 Dec 2026). Resume from "Part 2: next session, start here".** Round 2 (twelve questions, 29 Nov 2026) is logged before it under "Round 2". The round 2 prompt allows commits and pushes to `origin slm-builds-r2` without asking; the instructions below still hold for every other branch, and nothing is deleted without asking.

## Standing instructions from the user

- 12 Nov 2026, ~03:35 MST: "Do not delete, remove or commit anything to github till I say so", and take the recommended option for any further decision.
- 12 Nov 2026, ~12:50 MST: the user said to go ahead with the commit and push, and to add a to-do for the human team with the six questions (`HUMAN_TODO.md`). **Deleting or removing anything is still not cleared**, and a later commit or push needs its own go-ahead.
- 13 Nov 2026: "Push to github", said after the offer to commit the human evaluation results. Used for that one commit and push only; the diagram tools and figures were not part of that offer. Later the same day: "push the diagram tools and figures too", used for one more commit and push of exactly those. Deleting is still not cleared, and any later commit or push needs a new go-ahead.

## Status (13 Nov 2026, 04:10 MST)

**All 12 model builds have run and are scored. `results/RESULTS.md` is complete for the models. The work is committed on `slm-builds` and pushed to `origin/slm-builds`** (no pull request, no merge).

| Model | Seed 1 | Seed 2 | Seed 3 |
|---|---|---|---|
| Qwen3.5-2B | failed after 5 | failed after 5 | failed after 5 |
| Qwen3.5-4B | passed, attempt 3 | failed after 5 | passed, attempt 5 |
| Qwen3.5-9B | passed, attempt 2 | passed, attempt 2 | passed, attempt 1 |
| Qwen3.5-27B | passed, attempt 1 | passed, attempt 2 | passed, attempt 2 |

Still open:

1. **Human build: evaluated, committed and pushed.** On 12 Nov 2026 at 22:10 MST the user said to run the evaluation on `human-build`. `origin/human-build` is at `88f3e14` (Jason Penilla, 12 Nov 21:39 MST); the worktree is `/scratch/sghos104/human-build` (detached, nothing written into it). Slurm job 1254168 (node sc024, OOPS! reachable, 2 min 10 s) wrote `results/metrics/human.json` and rebuilt `results/RESULTS.md` with the `human` row. The S1 control matches the model rows (17 of 17 wells, 1 hop). On 13 Nov 2026 the user said "Push to github"; `results/RESULTS.md`, `results/metrics/human.json`, `slm/jobs/logs/evaluate_1254168.log` and this file were committed on `slm-builds` and pushed to `origin/slm-builds` (no pull request, no merge).
2. **Things found on the remote on 12 Nov, ~22:00 MST** (none done by this session): `slm-builds` was merged into `main` through pull request #2 (`7a5d14e`); `human-build` was branched from that `main`, so it contains `builds/qwen*` and `results/`; a second branch `human-build-sairaj` (`815f76c`, Sairaj Dalvi, one standalone commit) holds a different `builds/human/` and has not been evaluated.
3. **Diagram tools and figures** (`kg_diagrams.py`, `kg_diagrams_tbox.py`, `style.yaml`, `requirements.txt`, `tests/`, `figures_new/`, `figures_tbox/`, `figures_qwen_tbox/`): committed on `slm-builds` and pushed on 13 Nov 2026 after the user said "push the diagram tools and figures too". `figures_new/human_build/` and `figures_new/human_build_sairaj/` hold the figures of the two human `extension.ttl` files; the user was told they are derived from the human build before saying to push them.

4. **Second human build (`human-build-sairaj`, `815f76c`): evaluation run on 13 Nov 2026.** The user said "run the evaluation on human-build-sairaj too". Both human branches use the builder id `human`, so the standard job would have overwritten `results/metrics/human.json`. A one-off job script outside the repo, `/scratch/sghos104/eval_human_sairaj.sbatch`, runs the unchanged `slm/evaluate.py human --build-dir /scratch/sghos104/human-build-sairaj/builds/human --out-dir results/metrics_human-build-sairaj` and does not rebuild `results/RESULTS.md`. Worktree: `/scratch/sghos104/human-build-sairaj` (detached, nothing written into it). Job 1284216 (node sc069) wrote `results/metrics_human-build-sairaj/human.json` at 04:09 MST. OOPS! is `unreachable` in that file: the service answered from none of five nodes and the three in-script calls timed out, so rerun the job when OOPS! is back if the pitfall counts are wanted. Work folders (renamed, nothing deleted): `results/work/human/` is the `human-build` run again and `results/work/human-build-sairaj_815f76c/` is this run.
5. **Bug fixed in `slm/jobs/evaluate.sbatch`.** The list of nodes already tried was passed with `--export=ALL,TRIED="a,b"`; sbatch splits that value on commas, so only the first node survived and a job that could not reach OOPS! resubmitted itself without end. Seen on 13 Nov ~03:51–03:57 MST, when OOPS! answered from no node (11 thirty-second jobs, 1283390–1283907, cancelled by hand). Now `export TRIED` plus `--export=ALL`. The earlier evaluation jobs were not affected: each reached OOPS! on its first or second node.
6. **Paper prompt:** `prompts/paper_writing.md`, written on 13 Nov 2026 at the user's request for their local Claude Code. It carries the reviewer feedback, what was done, the results, the figure plan (at most 8 figures) and what gets submitted.
7. **Submission folder:** `submission/` (13 Nov 2026). The user said the assignment needs "both OWL files and the paper". `submission/owl/human/` holds the two human ontologies copied byte-for-byte from `origin/human-build` and `origin/human-build-sairaj`, an RDF/XML `.owl` conversion of each (rdflib, checked isomorphic to the Turtle), and the instance data from the two evaluation work folders. `submission/owl/llm/` holds the same for the Qwen builds whose `extension.ttl` parses. Nothing was edited or merged. The revised paper does not exist yet; only the two-page proposal PDF is in the repo.
8. **Pushed on 13 Nov 2026** after the user said "push everything to github": items 4–7, this file, and the job logs of that morning. That go-ahead is used for that push only. Deleting is still not cleared, and a later commit or push needs a new go-ahead.
9. **OOPS! for `human-build-sairaj` is still missing.** A probe at ~04:15 MST (job 1285266, node sc007) also got no answer. When the service is back: `sbatch slm/jobs/evaluate_human_sairaj_oneoff.sbatch` (a copy of the one-off script, kept in the repo), after renaming `results/work/human/` out of the way as in item 4.

Not in the commit (`.gitignore`): the base graph file `base/maine_base.nt.gz` (rebuild with `base/build_base.sbatch`), `base/parts/`, `results/work/`, the reasoner input files and the vLLM server logs.

Things a reader must know (also in `results/RESULTS.md`): D1, D2, D5, D6 below, and the two 2B attempts that were cut short by the context limit (Problems).

## Environment

| Item | Value |
|---|---|
| Node Claude Code runs on | `sc001`, an Open OnDemand VS Code job (`lightwork`, 1 CPU, 4 GB, 8 h limit, ends about 09:54 MST 12 Nov). Not a login node. Because it is small, all heavy CPU work (base graph, reasoning, evaluation) also goes through sbatch. |
| Slurm account | `grp_bshettah` confirmed (`sacctmgr`: `grp_bshettah||debug,private,public`) |
| GPUs on `public` | `a100` (80 GB A100-SXM4, feature `a100_80`), `a100.20gb` (MIG slices), `a30` (24 GB). H100/L40/H200 only on `general`/`htc`. Probe job 1168708 started at once on `sg235`: A100 80 GB, driver 615.71.09, CUDA 13.4. |
| Branch | `slm-builds`, created from `origin/sawgraph-kg-check` (e6ae11f). The local clone was on `main`, which lacks `build_pack/` and `loader/`. |
| Python | 3.12.15 venv at `/scratch/sghos104/venvs/slm` (made with uv 0.13.7) |
| Packages | vLLM 0.33.0 (PyPI release, 2 Nov 2026; torch 2.14.0 CUDA 13, transformers 5.20.2), rdflib 7.6.0, pyoxigraph 0.5.13, owlready2 0.51, networkx 3.7, requests 2.34.2 |
| Java | module `openjdk-17.0.3_7-gcc-12.1.0` (for owlready2's bundled HermiT) |
| HF cache | `HF_HOME=/scratch/sghos104/hf_cache` |

### Models (post-trained checkpoints, not `-Base`)

| Size | Repo | Commit |
|---|---|---|
| 2B | `Qwen/Qwen3.5-2B` | `15852e8c16360a2fea060d615a32b45270f8a8fc` |
| 4B | `Qwen/Qwen3.5-4B` | `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` |
| 9B | `Qwen/Qwen3.5-9B` | `c202236235762e1c871ad0ccb60c8ee5ba337b9a` |
| 27B | `Qwen/Qwen3.5-27B` | `fc05daec18b0a78c049392ed2e771dde82bdf654` |

All four are `Qwen3_5ForConditionalGeneration` (vision-language), text weights bfloat16, native context 262,144. They share one `tokenizer.json` (same md5).

### vLLM settings (from the model cards and the vLLM Qwen3.5 recipe)

- `vllm serve <snapshot> --language-model-only --reasoning-parser qwen3 --max-model-len 131072 --dtype bfloat16`
- `--language-model-only` is the recipe's text-only mode (skips the vision encoder).
- Thinking: `chat_template_kwargs: {"enable_thinking": true}` in every request. It must be explicit: 2B's chat template defaults to non-thinking, the other three default to thinking.
- The 2B card warns that 2B is prone to thinking loops in thinking mode. No action taken (settings stay identical); a loop shows up as an attempt that hits `max_tokens` with no answer.

## Decisions

| # | Decision | Why | Who |
|---|---|---|---|
| D1 | **Sampling: temperature 0.6, top_p 0.95, top_k 20 for all four models.** | Rule 3 says to use each model's own `generation_config.json`, but only 27B ships one (these values). 2B/4B/9B have none (HTTP 404). The values equal every card's "thinking mode, precise coding" recommendation and keep settings identical. | User, 12 Nov |
| D2 | **`--max-model-len 131072` for all four models** (prompt said 65536). `max_tokens` stays 32768 and attempts stay 5. | The prompt is 24,962 tokens (+ chat template). 65536 − 32768 leaves about 7,700 tokens for history, so repair attempts 3–5 would be rejected. The 27B card advises ≥128K context. | User, 12 Nov |
| D3 | Sbatch for CPU work too (see Environment). | The Claude Code node has 1 CPU / 4 GB. | Claude |
| D4 | Model downloads use `HF_HUB_DISABLE_XET=1`. | `cas-server.xethub.hf.co` is unreachable from Sol nodes; plain HTTPS works. | Claude |

| D5 | **OOPS! is out of the feedback loop for every build.** It runs after the loop, in `slm/evaluate.py`, on a CPU node that can reach it (`slm/jobs/evaluate.sbatch` probes OOPS! and resubmits itself to another node when the probe fails). | OOPS! (`https://oops.linkeddata.es/rest`) answers only from some Sol nodes. No answer (time-outs of 25–90 s) from `sc001` (4 probes, 02:40–04:15 MST), `sc091`, and the GPU nodes `sg021` (3 probes) and `sg239`. It answers in under 1 s from `sc015`, `sc023` and `sc067`. The builds run on GPU nodes, where it does not answer, so by the prompt's rule it is left out of the loop. Decided before any build started. An attempt to bridge the gap with a TCP relay job was refused by Claude Code's permission system and was not pursued. To put OOPS! in the loop one would have to run the driver on a CPU node that reaches OOPS! and point it at vLLM on the GPU node; not done. | Prompt rule (Step 0.8) |
| D6 | **HermiT runs with `--ignoreUnsupportedDatatypes`** (owlready2's `ignore_unsupported_datatypes=True`) for every build, human included. | Without it HermiT refuses any ontology or data that uses `xsd:gYear` ("not part of the OWL 2 datatype map"), a datatype `mapping_format.md` explicitly offers. Tested on an overseer-written fixture (`_probe/fixtures/`, never shown to a model). | Claude (recommended option) |
| D7 | **Reasoning uses the full TDB data, not the 200-row sample**, for every build. Hard timeout 1800 s per run; a timeout is recorded but not fed back. | Fixture timing on a `public` CPU node (job 1172028): full data (37,053 data triples) 182 s, 200-row sample 44 s. Under the 10-minute threshold. | Prompt rule (Step 2.3) |
| D8 | **Reasoner feedback lines.** Inconsistent → one line: `ERROR extension.ttl: the ontology with the loaded TDB data is inconsistent (HermiT reasoner). Explanation: …`, where the explanation is the output of `pellet explain` (the Pellet bundled with owlready2) on the same input, because HermiT's command line only says "Inconsistent ontology". A HermiT failure that is not an inconsistency (it cannot process the ontology) → one line with HermiT's own message. | "An inconsistency becomes one error line containing the reasoner's explanation." The verdict is always HermiT's. | Claude (recommended option) |
| D9 | `owl:imports` triples are removed from the reasoner input. | The three ContaminOSO files are given locally; `contaminoso_materialSample_ext.ttl` imports `coso:` and a reasoner would otherwise fetch it from the web. | Claude |
| D10 | **Block parsing.** A block counts only with the language tag `turtle` / `json` (case-insensitive) and a closing fence; the last such block of each kind is used. An unterminated block (answer cut off at `max_tokens`) is a missing block. | "take the last ```turtle block and the last ```json block". | Claude |
| D11 | **Loader check runs on every attempt**, also when a block is missing, so the model gets every error at once ("collecting every error"). Load, reason and OOPS! run only when both blocks are present and the check passes. | Step 2.3. | Claude |
| D12 | Each attempt's files live in `builds/<builder>/log/attempt_<k>/<builder>/`; the last attempt's files are copied to `builds/<builder>/`. Nothing is deleted or overwritten between attempts. An interrupted run resumes from its logged attempts. | "Keep the last attempt's files either way", and the user's no-delete instruction. | Claude |
| D13 | The prompt's file blocks use a 4-backtick fence with no language tag. | `build_pack/README.md` and `mapping_format.md` contain ``` fences themselves. | Claude |
| D14 | `--generation-config vllm` on the server; the driver sends temperature / top_p / top_k (read from 27B's `generation_config.json`), `seed`, `max_tokens` and `enable_thinking` explicitly with every request. | Keeps the server from silently applying different defaults per model. | Claude |

| D15 | **Jobs run Python from node-local disk.** `slm/jobs/build_local_venv.sbatch` (job 1173070) built the same environment under `/tmp` and saved it as `/scratch/sghos104/venvs/slm_local.tar` (9.5 GB); `slm/jobs/local_venv.sh` unpacks it to `/tmp/sghos104_slm_venv` at the start of each job. Versions are in `slm/requirements.lock.txt`. | /scratch (BeeGFS) is very slow for small files tonight: `import rdflib` took 93 s on `sc001` and 33 s on `sc011`, and `uv pip install vllm` into `/scratch/sghos104/venvs/slm` was still unpacking after more than an hour. | Claude |

(Later decisions are appended below as they are made.)

## Problems

- 12 Nov 02:48: first model download failed for all four (Xet CAS server unreachable). Retried over plain HTTPS (D4).
- OOPS! (`https://oops.linkeddata.es/rest`): two probes with a tiny ontology timed out (90 s and 30 s, no TCP answer on 443; port 80 only redirects to https). Final decision recorded under D5 before any build starts.
- 12 Nov ~03:15–04:30: **/scratch is very slow for small files.** `uv pip install vllm` into `/scratch/sghos104/venvs/slm` took about 75 minutes to unpack; imports took 30–90 s. Fixed with a node-local copy of the environment (D15).
- 12 Nov 04:20–04:30: **vLLM loaded weights from /scratch at a crawl** (2B's 4.2 GiB checkpoint was half loaded after 10 minutes). Fixed in `slm/jobs/run_model.sh`: the job copies the pinned snapshot to `/tmp/$USER_models/` (sequential copy, about 140 MB/s) and serves from there. Jobs 1173481 (4B) and 1173482 (9B) were cancelled while still loading and resubmitted. No build had started.
- 12 Nov 04:31: **I edited `slm/jobs/run_model.sh` while job 1173480 (2B) was executing it.** Bash reads a script as it runs, so that job would have resumed at the wrong place. It was still loading weights and had sent no prompt; I cancelled and resubmitted it (1174269). `run_model.sh` is now read-only. **Do not edit it while any model job is running**; make a new file instead.
- 12 Nov 04:40: **vLLM aborted at start-up on every model** ("Engine core initialization failed"). Its profiling run tried to JIT-compile FlashInfer's top-k/top-p sampling kernel, which needs `nvcc`, and the GPU nodes have none (`Could not find nvcc`). Fixed with vLLM's own switch `VLLM_USE_FLASHINFER_SAMPLER=0` in `run_model.sh` (PyTorch sampler). vLLM uses the PyTorch sampler for requests with an explicit seed in any case, and every request here has one, so this does not change how the runs are sampled. No prompt had been sent.
- 12 Nov 05:10: **Two attempts did not get the full `max_tokens`.** In `qwen3.5-2b-s1` and `qwen3.5-2b-s3`, attempts 2–4 each returned a 32,768-token answer (not thinking) with no complete blocks. Those answers stay in the history, so attempt 5 had about 122,000 prompt tokens and vLLM capped the output at the 131,072-token context: 8,795 and 8,383 tokens. vLLM 0.33.0 shortens the output in this case; it does not reject the request. A 262,144 context would have avoided it. Not re-run: that would change the settings for two runs only.
- The mock-server test of `run_build.py` (job 1173130) used the slow /scratch environment and produced no output for 8 minutes; check `/scratch/sghos104/SER531Project/_probe/mock/mock_test_1173130.log` if the loop logic is ever in doubt. The real 2B run is the first full test of the driver.

## Jobs

| Job id | What | State |
|---|---|---|
| 1168708 | GPU driver probe (a100) | completed |
| 1171485 | Base graph pull (`base/build_base.sbatch`) | completed, counts match |
| 1172028 | HermiT timing test on the fixture | completed (D6, D7) |
| 1172594 | `evaluate.py` test on the fixture | completed (314 s) |
| 1173070 | Node-local environment build (D15) | completed |
| 1173130 | Mock-server test of `run_build.py` (canned answers, no GPU) | see Problems |
| 1173480, 1173481, 1173482 | First 2B / 4B / 9B jobs | cancelled before any build started (see Problems: slow weight loading; 2B also because its script was edited while running) |
| 1173545–1173547 | Evaluation jobs tied to the cancelled jobs | cancelled |
| 1174269 (2B), 1174226 (4B), 1174228 (9B), 1174230 (27B) | Second round | failed or cancelled at vLLM start-up, before any prompt was sent (FlashInfer sampler kernel needs `nvcc`; see Problems) |
| 1174884, 1174888 | 2B / 9B pinned to a node | cancelled while pending (pinning gained nothing: `/tmp` is wiped between jobs) |
| **1175392** | **Qwen3.5-2B builds** (`slm/jobs/qwen3.5-2b.sbatch`) on `sg012` | completed 05:09; 0 of 3 passed |
| **1174886** | **Qwen3.5-4B builds** on `sg010` | completed 05:03; 2 of 3 passed |
| **1175394** | **Qwen3.5-9B builds** on `sg043` | completed 05:01; 3 of 3 passed |
| **1174890** | **Qwen3.5-27B builds** on `sg034` (one A100 80 GB, tensor parallel 1; KV cache 267,417 tokens at `--max-model-len 131072`) | completed 05:18; 3 of 3 passed |
| 1175393 (2B), 1174887 (4B), 1175395 (9B), 1174891 (27B) | Evaluation jobs (`slm/jobs/evaluate.sbatch`) | completed; all 12 `results/metrics/*.json` written, OOPS! answered for every build with a parseable `extension.ttl` |

If a build job dies, resubmit it with `sbatch slm/jobs/qwen3.5-<size>.sbatch`: finished builds are skipped and unfinished ones resume from their logged attempts. Then `sbatch slm/jobs/evaluate.sbatch qwen3.5-<size>-s1 qwen3.5-<size>-s2 qwen3.5-<size>-s3`.

## Checklist

- [x] Step 0.1–0.3 host, account, branch, PROGRESS.md
- [x] Step 0.4–0.5 venv and packages
- [x] Step 0.6 model weights downloaded (all four complete at 04:27; plain HTTPS)
- [x] Step 0.7 thinking switch
- [x] Step 0.8 OOPS! decision (D5: out of the loop)
- [x] Step 1 base graph (`base/maine_base.nt.gz`, 10,063,579 triples, counts match `sawgraph_dump/` exactly; see `base/README.md`)
- [x] Step 2 driver (`slm/make_prompt.py`, `slm/run_build.py`, `slm/validate.py`, `slm/config.json`)
- [x] Step 3 jobs (all 12 builds have a final status)
- [x] Step 4 evaluation of the 12 model builds (`results/metrics/`, `results/RESULTS.md`)
- [x] Step 4 evaluation of `human` (job 1254168 on `origin/human-build` `88f3e14`, 12 Nov 2026 22:12 MST; committed and pushed 13 Nov 2026)
- [x] Step 5 hand-off: committed and pushed to `origin/slm-builds` on 12 Nov 2026 after the user's go-ahead (no pull request, no merge)

---

# Round 2 (twelve questions, Deliverable 3)

Prompt: `prompts/sol_slm_builds_round2.md` (pasted by the user on 29 Nov 2026, 05:45 MST). Results are needed by Thu 3 Dec 2026; Deliverable 3 is due Sun 6 Dec 2026. A fresh session should read this section and resume from "Round 2 status".

## Next session: start here

**Superseded on 5 Dec 2026, 05:20 MST by the plan at the end of this file ("Round 2, part 2"). The items listed below as open were decided there.**

Updated on 5 Dec 2026 at 04:25 MST. Deliverable 3 is due Sunday 6 Dec 2026.

**Where things stand.** Round 2 is finished: the twelve round 2 builds, the twelve round 1 builds and the round 2 human build are all scored on twelve questions, with OOPS! filled in where the service could scan. Branch `slm-builds-r2`, everything pushed to `origin/slm-builds-r2`. No pull request, no merge.

**First commands of a new session** (the node, the job id and `/tmp` will be different; nothing from an earlier session's `/tmp` survives):

```
hostname                                   # must not be sol-login*
cd /scratch/sghos104/SER531Project/SER531Project_Team3
git status -sb                             # expect: ## slm-builds-r2...origin/slm-builds-r2, nothing modified
git fetch origin && git log --oneline -3 origin/human-build-v2    # has the human build moved past 39a55ce?
squeue -u $USER                            # no job of this task should be running
```

**Done on 5 Dec 2026:**

1. **OOPS! counts filled in** for `results/metrics_r2/` with `slm/oops_fill.py` (the service was back, HTTP 200). 11 of the 18 builds with a parseable `extension.ttl` were scanned. For the other 7 the service answers HTTP 200 with an error document ("OOPS! something went wrong. There was an unexpected error.") on every try, also with a `pretty-xml` serialization: `qwen3.5-4b-r2-s1`, `-4b-r2-s2`, `-4b-r2-s3`, `qwen3.5-27b-r2-s1`, `qwen3.5-9b-s1`, `qwen3.5-9b-s3`, `qwen3.5-27b-s3`. Their OOPS! columns read `n/a`.
2. **Bug found in the round 1 OOPS! handling** (`slm/validate.py`, `oops_scan`): an error document has no pitfalls, and the code returned status `ok` with zero pitfalls. Fixed on 5 Dec: it now returns status `error` with `service_error: true`. `slm/oops_fill.py --recheck-empty` scans again where a scan came back empty. The build loop never calls OOPS! (D5), so no model run is affected.
3. **Human build, round 2, evaluated.** `origin/human-build-v2` at `39a55ce` (Jason Penilla, 4 Dec 22:56; contains `extension.ttl`, `mapping.json`, `alignment.md`, `notes.md`, twelve gold queries, no `transcript/` folder). Worktree `/scratch/sghos104/human-build-v2` (detached, nothing written into it). Job 3192102 (node `sc050`, 2 min) wrote `results/metrics_r2/human.json`: parses, 0 loader errors, loads, consistent; OOPS! error document (`n/a`); 6 classes, 4 object properties, 10 datatype properties, 4 individuals (the loader warns that six terms are outside the build's namespace: `schema:Observation`, `schema:CreativeWork`, `schema:author`, `schema:value`, `schema:datePublished`, `skos:closeMatch`); recall 1; only `row_id` unused; every answer reached on the eleven questions that have one; new terms with label 0.75, with comment 0.75; TDB nodes with label 1; join 1. If the branch moves again, rerun: `git -C /scratch/sghos104/human-build-v2 fetch origin && git -C /scratch/sghos104/human-build-v2 checkout --detach origin/human-build-v2 && sbatch slm/jobs/evaluate_r2.sbatch human /scratch/sghos104/human-build-v2/builds/human`.

**Open, needs the user:**

- **Three OOPS! zeros in round 1 are probably not zeros.** `results/RESULTS.md` and `results/metrics/` show 0 / 0 / 0 pitfalls for `qwen3.5-9b-s1`, `qwen3.5-9b-s3` and `qwen3.5-27b-s3`. These are exactly the round 1 builds for which the service returns the error document now, and the round 1 code would have read that as zero. The 12 Nov answers were not kept, so it cannot be proven. The round 1 summary rows for 9B and 27B include those zeros in their medians. Round 1 files were not changed (rule 3); correcting them needs the user's go-ahead. `results/RESULTS_r2.md` says this under "What changed from round 1". `prompts/paper_writing.md` carries the round 1 summary table with its OOPS! columns (line 224 on) and would need the same correction; `submission/README.md` quotes no OOPS! numbers.
- **The Deliverable 3 requirements are not in the repo** (asked by the user on 5 Dec; no file on any branch). Known only second-hand: due 6 Dec 2026; the ontology must connect "to an upper-level pre-existing ontology such as Schema.org or WikiData or Google Data Commons" and the cross-source queries need question, data sources and one sentence on what the integration makes possible (`build_pack/HUMAN_ARM_ROUND2.md`); the final report must disclose every use of AI (same file); "both OWL files and the paper" (user, 13 Nov); the reviewer feedback on the proposal (`prompts/paper_writing.md`). The user was asked to add the assignment text.
- **B5** has an empty expected answer; **B3 searched from the facilities** reaches every answer by shortcuts. Both were reported on 29 Nov and are still undecided.
- **Not asked for and not done:** running the twelve gold queries of `human-build-v2` against the builds; re-scoring the two round 1 human builds on twelve questions; OOPS! for `human-build-sairaj` in round 1's `results/metrics_human-build-sairaj/` (the service is back, but that folder is a round 1 path).
- Smaller choices made without asking: R1 to R8 under "Round 2 decisions".

**Rules that still hold:** see "Round 2 standing rules" next. In short: commits and pushes to `origin slm-builds-r2` need no go-ahead; nothing is deleted without asking; round 1 paths, the human branches, `main` and `d3-round2` are not written to; inference and heavy work only in sbatch jobs under `grp_bshettah`.

## Round 2 standing rules (from the prompt)

- Branch `slm-builds-r2`, created from `origin/d3-round2` (`2dfa677`). **Commit and push to `origin slm-builds-r2` is allowed without asking.** No pull request, no merge.
- **Nothing is deleted or removed without asking.** Round 1 paths are not modified: `builds/qwen3.5-*-s[123]/`, `results/metrics/`, `results/metrics_human-build-sairaj/`, `results/RESULTS.md`, `base/maine_base.nt.gz`.
- No writes to `builds/human/` or to the branches `human-build`, `human-build-sairaj`, `human-build-v2`, `main`, `d3-round2`.
- Same protocol as round 1 (D1 to D15 all kept). The only change for the models is the content of `build_pack/` and the builder id.

## Round 2 status (29 Nov 2026, 08:25 MST)

**All twelve round 2 builds have run and are scored, the twelve round 1 builds are re-scored on twelve questions, and `results/RESULTS_r2.md` is complete for the models.** Everything is committed on `slm-builds-r2` and pushed to `origin/slm-builds-r2` (no pull request, no merge).

| Model | Seed 1 | Seed 2 | Seed 3 |
|---|---|---|---|
| Qwen3.5-2B | failed after 5 | failed after 5 | failed after 5 |
| Qwen3.5-4B | passed, attempt 4 | passed, attempt 4 | failed after 5 |
| Qwen3.5-9B | passed, attempt 3 | failed after 5 | passed, attempt 2 |
| Qwen3.5-27B | passed, attempt 2 | passed, attempt 2 | passed, attempt 1 |

- Step 0 done: node `sc001` (OOD VS Code job 2682685, 1 CPU, 4 h limit, ends about 09:42 MST), branch created, round 1 files present on the branch, venv tar / model snapshots / Java module all still in place.
- Step 1 done: builds 05:52 to 06:25 MST. Three 2B attempts were cut short by the context limit (see "Round 2 findings").
- Step 2 done: `base/maine_base_r2.nt.gz` (53,783,283 bytes, 10,544,900 triples, sha256 `5a5f560479d8fb67557bba1312ea114fa980842fd7d16936e276bdbc9d781fcc`), job 2682759, 06:06 MST. Every count matches `sawgraph_dump/`. Details in `base/README_r2.md`. The user was told the path and size right after it was built.
- Step 3 done: `slm/evaluate.py --round 2`; `results/metrics_r2/` has 24 files (12 round 2 ids, 12 round 1 ids); `results/RESULTS_r2.md` is built by `slm/make_results_r2.py`.

Open on 29 Nov; items 1 and 2 were closed on 5 Dec 2026 (see "Next session: start here"):

1. **OOPS! pitfall counts are missing for every build in `results/metrics_r2/`.** The service itself was down all morning (HTTP 503 "maintenance downtime or capacity problems" from `oops.linkeddata.es`, from every node tried, first seen 06:10 MST, still so at 08:24 MST). When it answers again, run inside a job or on a compute node: `python slm/oops_fill.py results/metrics_r2` and then `python slm/make_results_r2.py`, and commit the changed files. `python slm/oops_fill.py results/metrics_r2 --probe` only tests the service. The round 1 OOPS! results in `results/metrics/` are untouched.
2. **Human build, round 2.** `origin/human-build-v2` did not exist at 05:47, 07:30 and 08:24 MST (`git fetch origin`). When it contains `builds/human/extension.ttl` and `mapping.json`: `git fetch origin human-build-v2 && git worktree add /scratch/$USER/human-build-v2 origin/human-build-v2 && sbatch slm/jobs/evaluate_r2.sbatch human /scratch/$USER/human-build-v2/builds/human`. The job writes `results/metrics_r2/human.json` and rebuilds `results/RESULTS_r2.md` with a `human` row. Nothing is written into the worktree.
3. **Not done, not asked:** the two round 1 human builds (`human-build`, `human-build-sairaj`) were not re-scored on twelve questions. Both use the builder id `human`, so each would need its own `--out-dir` and `--work-root`, as the round 1 one-off job did.

## Round 2 changes to the code

| File | Change |
|---|---|
| `slm/common.py` | `BUILDER_RE` also accepts `qwen3.5-<size>-r2-s<seed>`; new `builder_round()` and `all_model_builders_r2()`. Round 1 ids parse as before. |
| `slm/jobs/run_model_r2.sh` | Copy of `run_model.sh` (read-only, as round 1's). The only differences are the builder id passed to `run_build.py` (`-r2-`) and the log tag. |
| `slm/jobs/qwen3.5-<size>-r2.sbatch` | Copies of the round 1 job files (same resources and limits) that call `run_model_r2.sh`. |

| `slm/evaluate.py` | New `--round 2` (twelve questions, `base/maine_base_r2.nt.gz`, output `results/metrics_r2/`, work files `results/work_r2/`) and `--work-root`. Without `--round 2` it behaves as in round 1. The first six questions are computed by the same code; `Combined.bfs` gained an optional `max_hops` whose default is the round 1 limit. |
| `slm/jobs/evaluate_r2.sbatch` | Round 2 copy of `evaluate.sbatch`: calls `evaluate.py --round 2` and `make_results_r2.py`. `NO_OOPS_HOP=1` skips the node hopping when OOPS! itself is down. |
| `slm/oops_fill.py` | Fills OOPS! into metrics files whose scan got no answer, with the same call the evaluation makes. `--recheck-empty` (5 Dec) scans again where a scan came back empty. |
| `slm/validate.py` | 5 Dec 2026, `oops_scan` only: an OOPS! error document is reported as status `error`, not as a scan with zero pitfalls. Nothing the build loop uses was changed. |
| `slm/make_results_r2.py`, `results/results_header_r2.md` | Build `results/RESULTS_r2.md`. Round 1's `make_results.py` and `RESULTS.md` are only read. |
| `slm/trace_path.py`, `slm/jobs/trace_path.sbatch` | Print one shortest path behind each B3 hop count of a build. Reads only. |
| `base/build_base_r2.py`, `base/build_base_r2.sbatch` | Round 2 base graph (round 1 file plus facility, industry, flow path, S2 cell and county triples). |
| `.gitignore` | `base/maine_base_r2.nt.gz`, `base/parts_r2/`, `results/work_r2/`. |

`slm/make_prompt.py`, `slm/run_build.py`, `slm/config.json`, `slm/models.json`, `slm/make_results.py` and `loader/` are unchanged. `slm/validate.py` was unchanged for all builds and for the 29 Nov evaluations; see the row above for the 5 Dec change.

## Round 2 decisions

| # | Decision | Why |
|---|---|---|
| R1 | **Base graph: `kwg:sfCrosses` keeps only S2 cell objects (98,809 triples).** `sawgraph_dump/flowpath_s2.csv.gz` has 101,349 rows; 2,540 of them are a flow path crossing another flow path, not a cell. | The prompt's table says "`kwg:sfCrosses` S2 cell". The 101,349 in its check column is the CSV row count, which includes the 2,540. |
| R2 | **Base graph: the self edges of `hyf:downstreamFlowPath` are kept** (64,247 triples = 32,004 edges to another flow path, as in the CSV, plus 32,243 edges from a flow path to itself). | They are SAWGraph's own triples; the CSV query had filtered them out. |
| R3 | **Base graph: industry codes are the 2,125 `fio:Industry` nodes with a `dcterms:identifier`** (the scope in `sawgraph_pull.py`). 165 other industry IRIs that Maine facilities link to (older NAICS vintages, no identifier, 4 with a label) appear only as objects of `fio:ofIndustry`. | The prompt's check is 2,125 codes. |
| R4 | **S3 answers:** one per facility (21) plus one per facility that has an industry (17), reached at any of the industry codes that facility links to. | "the EPA PFAS facilities in the county, and for each its industry"; the prompt's check is "21 facilities (17 with an industry)". |
| R5 | **B3 is searched from the paper facilities to each substance's TDB row nodes** (the B2 target), with the same 6-hop limit as every other question. Two more searches are stored next to it: the same with a 12-hop limit (`B3_12hops`), because B3's own route (facility, cell, flow path, cell, sample point, observation, substance, row) is at least 7 hops, and the B2 search from each substance itself (`B3_from_substance`). | The prompt gives the facilities as start nodes and says the substances "must be connected to those rows, as for B2". |
| R6 | **B4: one search per substance**, to each distinct `removal_value` of its Full-scale GAC "Percent Removal" rows. "Detected most often" counts distinct results with a numeric value at `featureType.PWSW` sample points. | "the removal values of their full-scale granular activated carbon rows". |
| R7 | **B5: one search per tied well.** Two wells tie at 24 distinct detected substances. | "If several wells tie, the answer covers each of them." |
| R8 | **Round 2 evaluation work files go to `results/work_r2/`**, so the round 1 folders in `results/work/` are not overwritten. | Rule 3. |

## Round 2 findings to report

- **B5's expected answer is empty.** For both tied wells (EGAD sample points 142901 and 143002, 24 distinct detected substances, 23 with TDB rows) no process has a Full-scale row at 90 % or more for every one of the 23; 11 of the 23 have no such row for any process. The path search for B5 has nothing to reach and reads `n/a` for every build. The metrics files list, per well, how many substances each process qualifies for (Granular Activated Carbon 11, Membrane Separation 7, Ion Exchange 3).
- **B3 searched from the facilities does not follow B3's route.** Its route is at least 7 hops; the answers are reached in 3 to 5 hops by other paths in every build: through `owl:Thing` (facility, industry code, `owl:Thing`, a crosswalk IRI of the substance), or through a shared literal (facility, industry code, its identifier "22", a TDB result whose `removal_raw` is "22"), or through a sample point in the facility's own cell. Traced with `slm/trace_path.py` (`slm/jobs/logs/trace_path_2683431.log`). The 12-hop variant gives the same hop counts in all 15 builds that load. "B3 from substance" (the B2 search over B3's substances) is reported next to it.
- The base-graph computation reproduces the local check: S2 = 30 substances, S3 = 21 facilities (17 with an industry), B4 = PFOA, PFBA, PFPeA, PFHpA, PFHxA. S2, B3 (every step of the chain), B4's order and B5's wells and substances were also recomputed from the CSVs in `sawgraph_dump/` and agree. B4's counts differ by a few from the CSVs (PFOA 9,041 in the base graph, 9,044 in the CSV): the base-graph count takes `isNumeric` literals, the CSV extract takes anything that looks like a number. The top five and their order are the same.
- T4 = Adsorptive Media, Ultraviolet Irradiation.
- B3: 47 paper facilities (45 with an S2 cell), 87 flow paths cross their cells, 732 flow paths with everything downstream, 351 sample points in the cells those cross, 19 of them with a surface-water detection, 25 substances detected, 24 with TDB rows, 6 with no Full-scale row.
- Controls S1, S2 and S3 are identical in all 15 builds that load. For all 12 round 1 builds, every A column (other than OOPS!), every B column and every column of the six round 1 questions has the same value in `results/metrics_r2/` as in `results/metrics/`.
- Three round 2 attempts did not get the full `max_tokens` (context limit): `qwen3.5-2b-r2-s1` attempt 5, `qwen3.5-2b-r2-s2` attempts 4 and 5. Round 1 had two.
- Run settings in `run.json` are identical to the round 1 run of the same model and seed for 12 of 12 round 2 runs.

## Round 2 prompt

Built by the unchanged `slm/make_prompt.py`. Compared section by section with the round 1 prompt as logged in `builds/qwen3.5-9b-s1/log/prompt.txt`: only `build_pack/README.md` (two lines, "six" to "twelve") and `build_pack/competency_questions.md` differ, plus the builder id.

| | Round 1 | Round 2 |
|---|---|---|
| Text tokens (system + user, shared tokenizer) | 24,957 | 26,059 |
| User message characters | | 79,037 |

Room for five attempts in the 131,072-token context: attempt 5 keeps its full 32,768 `max_tokens` as long as its prompt (the build prompt plus four earlier answers and four feedback turns) stays under 98,304 tokens, which leaves about 72,200 tokens for the history. In round 1 the largest attempt-5 prompt of a run with ordinary answers was 52,254 tokens (`qwen3.5-4b-s3`), which would be about 53,400 with the longer prompt. The case that did not fit in round 1 still does not fit: a run whose earlier answers are each 32,768 tokens long (`qwen3.5-2b-s1`, `-s3`) reaches about 122,000 prompt tokens at attempt 5, and vLLM then shortens that attempt's output. Settings are unchanged (rule 2), so this can happen again in round 2 and will be reported.

## Round 2 jobs

| Job id | What | State |
|---|---|---|
| 2682718 | Qwen3.5-2B round 2 builds (`slm/jobs/qwen3.5-2b-r2.sbatch`) on `sg003` | completed 05:52–06:06; 0 of 3 passed |
| 2682719 | Qwen3.5-4B round 2 builds on `sg028` | completed 05:52–06:05; 2 of 3 passed |
| 2682720 | Qwen3.5-9B round 2 builds on `sg045` | completed 05:53–06:02; 2 of 3 passed |
| 2682721 | Qwen3.5-27B round 2 builds on `sg023` | completed 05:53–06:25; 3 of 3 passed |
| 2682759 | Round 2 base graph (`base/build_base_r2.sbatch`) on `sc039` | completed 06:02–06:06 |
| 2682803–2682815 | Test evaluation of `qwen3.5-9b-r2-s3`; hopped 8 nodes looking for OOPS! (HTTP 503 everywhere), then ran on `sc069` | completed 06:15 |
| 2682896, 2682897, 2682898, 2682899 | Round 2 evaluation of the 2B, 4B, 9B, 27B round 2 builds (`slm/jobs/evaluate_r2.sbatch`, `NO_OOPS_HOP=1`) | completed 06:20–06:36 |
| 2682900–2682903 | Round 2 evaluation of the round 1 builds (2B, 4B, 9B, 27B) | completed 06:20–06:33 |
| 2683051, 2683431 | `slm/jobs/trace_path.sbatch` (B3 paths of `qwen3.5-27b-r2-s1` and `qwen3.5-9b-r2-s3`). The first log has a wrong start-node count in its header line (display bug, fixed before the second run). | completed 06:38 and 07:07 |
| 3192102 | Round 2 evaluation of the human build (`origin/human-build-v2` at `39a55ce`) on `sc050`, 5 Dec 2026 | completed 04:15–04:17 |

If a build job dies: `sbatch slm/jobs/qwen3.5-<size>-r2.sbatch` (finished builds are skipped, unfinished ones resume from their logged attempts).

---

# Round 2, part 2: every Qwen build against the human build (5 Dec 2026)

Prompt: `prompts/sol_round2_vs_human.md` (pasted by the user on 5 Dec 2026, about 05:20 MST; copied from the session transcript, unchanged, with the Deliverable 3 text at its end). **Everything is due today, Saturday 5 Dec; Deliverable 3 is due Sunday 6 Dec.** A fresh session reads this section first.

## Part 2: next session, start here

Updated 5 Dec 2026, 12:42 MST (VS Code job 3199057 on `sc001`, started 09:09, eight hours). Earlier sessions of the day: 3191881 (ended about 06:03), 3194689 (ended about 09:04).

**Check of 6 December, 02:05 MST: the human branch moved, and nothing has to change.** `origin/human-build-v2` went from `39a55ce` to `2d3dcf5` (Sairaj Dalvi, 5 Dec 20:52, "Add loader output: tdb_data.ttl and load_report.json"). The commit adds two files and changes none: `extension.ttl`, `mapping.json` and the twelve query files are as at `39a55ce`. The added `builds/human/tdb_data.ttl` is byte for byte the file the ground truth was built on (`results/work_r2/human/human/tdb_data.ttl` and `submission/owl/human/human-build-v2_data.ttl`; SHA-256 `d88597e6…99e9a`, 40,792 triples). The added `load_report.json` equals ours apart from the order of the six warnings. So the ground truth, the tables and the citations of commit `39a55ce` stand. Nothing was written to the human branch.

**Final state, 12:40 MST: round 2 part 2 is complete and pushed.** Finisher 2 (job 3198432) ran at 12:36: `python slm/make_comparison.py` prints `complete: True` (method A 15 of 15 builds, method B 15 of 15, method C 576 of 576 runs scored for each answerer, no second run pending), commit `1e5bb7c` pushed, `HEAD` = `origin/slm-builds-r2`. No job is running or pending. Nothing is left to run for Steps 0 to 8.

- Second runs in method C over all 16 graphs: Gemma 30 runs hit the 900 s limit, 1 finished in its second run (B5 on 27b-r2-s1); Qwen answerer 25 hit it, none finished in the second run. No cell of the eleven-question tables changed through a second run. In method B one cell changed (B3 of 27b-r2-s1).
- Still open, for people: the report PDF, the UI screenshots and the video (`docs/deliverable3_checklist.md`); sending the proposed `S3.rq` and `B5.rq` to their owners (`results/gold_r2/README.md`).
- An untracked file named `0` (2 bytes, written 07:53 on 5 Dec, most likely by a mistyped redirect in a session command) sits at the repo root. It is not committed and was left alone because nothing is deleted without go-ahead.

**State at 11:49.** Qwen answerer: all 576 runs made by 11:37. The two jobs (3194354, 3196667) then only held duplicate requests (one each, about 27 tokens a second, up to 32,768 tokens per attempt), so I cancelled both at 11:47; all 576 run files were checked readable. Overlap of the two jobs, all on `qwen3.5-27b-s2`: eight runs made by both (B3 s1 to s3, B4 s1 and s2, T2 s1 and s2, T4 s1; files hold the copy that finished last) and two (B5 s1, s2) where the unfinished second copy overwrote the `attempt_1` log files; the run file and its query are from the finished copy. Scoring stage 2 (`3198416` to `3198431`) started at 11:48 on all 16 graphs; it also makes the second runs of answerer timeouts. Finisher 2 (`3198432`) regenerates and pushes after it.

Method B second runs finished at 10:55 and were recorded and pushed by finisher `3199186` (`9be3b01`): only B3 of 27b-r2-s1 counts (223 s). T4 and B2 of 27b-s1 and 27b-s2, B2 of 27b-s3 and 9b-s3 hit the 7,200 s limit too; B5 of 27b-s3 and 9b-s3 finished in 3,422 s and 3,447 s (no rows), over 900 s, so they stay timeouts. Method C second runs on the human graph and the three 27B round 2 graphs (jobs 3199182 to 3199185, pushed in `ba40351`): 18 runs, 17 hit the limit again, 1 finished (Gemma, B5 on 27b-r2-s1).

**State at 09:22: second runs of queries that hit the time limit (decided with the user at 09:15).** The first supplementary job (3198820) finished B3 of `qwen3.5-27b-r2-s1` in 223 s on node `scc003`; the first run had hit the 900 s limit on node `sc100`. Timing depends on the node. Rule now applied to B and C alike: a query that hit the limit is run once more with the same text; the second run counts if it finishes within the same 900 s, the cell is marked `§`, and the first run is kept in the result file. A query over 900 s twice stays a timeout (0).

- Method B: `slm/second_run.py --tag limit2h --jobs 3198820 3198821 3198822 3198823 3198824` copies the finished second runs into `results/vs_human_r2/<builder>.json` (`B_second_run_of_timeouts`) and `results/sparql_r2/<builder>/<ID>.second_run.result.csv`. Done for 27b-r2-s1 (B3 counts: 8/8). Jobs 3198821 to 3198824 (27b-s1, 27b-s2, 27b-s3, 9b-s3) were still running at 09:22; finisher `3199186` records them, regenerates and pushes when they end (`slm/jobs/finish_r2.sbatch` now calls `second_run.py`).
- Method C: `slm/exec_answers.py answerer` now runs the timed-out queries of the graph a second time by itself, after scoring (first run kept as `first_execution`, `first_score` in the run file). Jobs `3199182` to `3199185` do this for the four graphs whose runs are all made (human, 27b-r2-s1, s2, s3). For the other twelve graphs the stage 2 jobs (`3198416` to `3198431`) do it, because they run the same script.
- `python slm/make_comparison.py | tail -1` says `complete: True` only when no second run is pending (it prints the two counts).

**State at 08:50 (last entry of session 3194689; at 08:56 the five supplementary jobs were running, stage 1 had scored two of its twelve graphs, Qwen was at 286 of 576).** Gemma answerer finished: 576 of 576 runs, no infrastructure error (job 3195649, pushed in `b27e37c`). Qwen answerer: 269 of 576 runs at 08:49, about two runs a minute with both jobs (3194354 and 3196667, 9 and 11 hours of their limits left), so about 11:15 MST. Scoring stage 1 (`3198403` to `3198414`) started at 08:48 when the Gemma job ended; finisher 1 (`3198415`) pushes after it. Stage 2 (`3198416` to `3198431`) and finisher 2 (`3198432`) wait for the Qwen jobs (`afterany`), so the final commit is expected around noon MST with no session attached. **Check after that:** `tail -3 slm/jobs/logs/finish_r2_3198432.log` must end with `== pushed` and `exit 0`, and `python slm/make_comparison.py | tail -1` must say `complete: True`; if it says `PUSH FAILED`, run `git push origin slm-builds-r2` from a session.

**Supplementary runs with a two-hour limit (submitted 08:50, jobs `3198820` to `3198824`, `htc`).** Method B has rewritten queries that are expressible and hit the 900 s limit: B3 on `qwen3.5-27b-r2-s1`; T4 and B2 on `qwen3.5-27b-s1` and `qwen3.5-27b-s2`; B2 and B5 on `qwen3.5-27b-s3` and `qwen3.5-9b-s3`. These five jobs run the same rewritten queries of those five builds with a 7,200 s limit (`TAG=limit2h`, `TIMEOUT=7200`). They change no result file: table B keeps the one 900 s limit. Their output is in `results/work_r2/exec_trials/limit2h/` (git-ignored) and, line by line with seconds, rows, exact match and F1, in `slm/jobs/logs/exec_answers_<job>.log` (tracked; finisher 2 commits the logs). To report them, copy the lines of the questions that timed out into a tracked file and say they are supplementary.

**State at 08:46.** Method B is complete for all 15 builds and pushed (`5995a23`; table B of `results/COMPARISON_r2.md`). Method C: the human graph and the three 27B round 2 graphs are scored for both answerers; Gemma had made 572 of 576 runs and Qwen 256 of 576; the other graphs are scored by the queued jobs below. What is left is waiting for those jobs, then checking the final files.

**State in one paragraph (written 07:45).** Steps 0, 1, 2, 5, 7 (code) and 8 are done and pushed. Step 2 result: the ground truth agrees with the evaluator on 12 of 12 questions (`results/gold_r2/README.md`). Step 4 (method B): all queries are rewritten (`results/sparql_r2/`), **but the human-to-human positive control has to pass before any build counts**; see "Method B control" below. Step 3 (method C): both answerers are generating; scoring has to be done after they finish. Step 6 (`results/COMPARISON_r2.md`) is generated by `python slm/make_comparison.py` from whatever exists and says at its top how complete it is.

**Jobs that finish the work by themselves (resubmitted at 08:26 on the `htc` partition, because jobs on `public` were given start times one to two hours away; nothing to do unless one fails):**

- Method B: **control 3 passed at 08:13** (job 3196882: 9 of 9 gold answers reproduced). Per-build jobs: `3197364` (27b-r2-s1, done 08:30) and `3197365` (27b-r2-s2) on `public`; `3198389` to `3198401` (the other 13 builds) and `3198402` (S1 to S3 once, on `qwen3.5-27b-r2-s3`) on `htc`, all running at 08:30.
- Method C scoring, stage 1: `3197424` to `3197427` (human and the three 27B round 2 graphs, running since 08:05) and `3198403` to `3198414` (the other 12 graphs, start when the Gemma job 3195649 ends).
- Finisher 1, job `3198415` (`slm/jobs/finish_r2.sbatch`): after the per-build jobs and stage 1 it regenerates `results/COMPARISON_r2.md` and `results/RESULTS_r2.md`, commits the result paths and pushes over SSH.
- Method C scoring, stage 2: `3198416` to `3198431` (all 16 graphs again, start when both Qwen jobs 3194354 and 3196667 have ended; runs that have a score are skipped).
- Finisher 2, job `3198432`: the same after stage 2. Its commit is the final state if nothing failed: check `python slm/make_comparison.py | tail -1` says `complete: True`.

**Known open point for method B:** a rewritten query that is expressible can still hit the 900 s limit on a build whose shape makes `FILTER NOT EXISTS` slower (first case: B3 on `qwen3.5-27b-r2-s1`, where the scale is a node of its own). It is shown as `t/o` and scores 0. The human team's own `B3.rq` needed 4,793 s. A supplementary run of the timed-out questions with a two-hour limit would show whether the answer is right: `python slm/exec_answers.py ported --graph <builder> --timeout 7200 --tag limit2h` inside a job (results go to `results/work_r2/exec_trials/limit2h/`, which git ignores; copy the numbers into a tracked file to report them).

**First commands:**

```
hostname; cd /scratch/sghos104/SER531Project/SER531Project_Team3; git status -sb; git log --oneline -5
squeue -u $USER -o "%i %j %T %M %R"
tail -3 slm/jobs/logs/finish_r2_*.log 2>/dev/null          # the batch jobs that commit and push results by themselves
grep -h "positive control" slm/jobs/logs/exec_answers_*.log  # method B control
for a in gemma-4-31b qwen3.5-27b; do echo $a $(find results/answerer_r2/$a -maxdepth 2 -name "*_s[0-9].json" | wc -l) of 576; done
python slm/make_comparison.py | tail -1                        # complete: True when everything is scored
```

**Then, in this order:**

1. **Method B control.** `results/vs_human_r2/human.json` must show exact = 1 for T1 to T4 and B1 to B5 (job log line `== positive control for human: every answer reproduced`). The per-build jobs (`port-<builder>`) start only after the control job exits 0. If the control fails, fix `slm/port_query.py` first (see "Part 2 facts": two controls failed on timeouts because of the form of the rewritten queries, not because of the run conditions). Do not run a build before the control passes.
2. **Method C scoring.** When an answerer job has finished: `sbatch slm/jobs/exec_answers.sbatch answerer <graph>` for each of the 16 graphs (runs that have a score are skipped; for `human` use `--export=ALL,REDO=1` once, because job 3196002 scored some human runs under the bad conditions of the first control). Then `python slm/make_comparison.py`.
3. **Final files.** `python slm/make_comparison.py` and `python slm/make_results_r2.py` (the reference-build section shows the control), commit, push. Check `results/KG_STATS_r2.md` exists (job 3196493). Then the final message the prompt asks for: where the ground truth agrees and disagrees with the evaluator, tables A, B, C, what could not be done.

**Rules (the same as before, restated in the prompt):** commit and push to `origin slm-builds-r2` without asking, after each step; no pull request, no merge; delete nothing; never edit a build's files; no writes to `builds/human/`, the human branches, `main` or `d3-round2`; inference and heavy work only in sbatch jobs under `grp_bshettah`. Numbers only, no conclusions about the research questions.

**Pushing without a session.** `git push` in a VS Code session uses the session's GitHub login. A batch job cannot use it; `slm/jobs/finish_r2.sbatch` pushes over SSH with the account's GitHub key (`git -c url."git@github.com:".insteadOf="https://github.com/" push origin slm-builds-r2:slm-builds-r2`). It regenerates `results/COMPARISON_r2.md` and `results/RESULTS_r2.md` and commits only result paths.

**One-off go-ahead (5 Dec), used:** `qwen3.5-9b-s1`, `qwen3.5-9b-s3` and `qwen3.5-27b-s3` read `n/a` in the OOPS! columns of `results/RESULTS.md` and of the table in `prompts/paper_writing.md` (`08879aa`). `results/metrics/` is unchanged, so **do not regenerate `results/RESULTS.md` with `slm/make_results.py`**: it would put the zeros back.

## Part 2 checklist

- [x] Plan saved: `prompts/sol_round2_vs_human.md`. Deliverable 3 text saved unchanged: `docs/deliverable3_requirements.md`.
- [x] **Step 0, answerer model.** `google/gemma-4-31B-it` downloaded (job 3195387 after the first download 3193935 stalled at 49.8 GB and was cancelled; 62.6 GB) and served on the first attempt (job 3195388: vLLM 0.33.0, text only, bfloat16, no quantization, two A100 80 GB, tensor parallel 2, `--reasoning-parser gemma4`; thinking arrives in `reasoning`, the query in `content`; KV cache 793,766 tokens). The 26B fallback was not needed.
- [x] **OOPS! correction of round 1** (`08879aa`).
- [x] **Step 1.** `results/RESULTS_r2.md` has the section "Reference build (ground truth)" with the checks; the human row is out of the summary and per-run tables; the round 1 OOPS! line is reworded (`90e7d2e`). The row "Positive control of the query rewriting" appears there once `results/vs_human_r2/human.json` exists: rerun `python slm/make_results_r2.py`.
- [x] **Step 2.** `results/gold_r2/` and its `README.md`: 12 of 12 agree with the evaluator. Ground truth files: the human team's for S1, S2, T1 to T4, B1, B2, B3 (B3 with a two-hour limit: 4,793 s), B4; `proposed/S3.rq` (pyoxigraph cannot parse the prefixed county IRI) and `proposed/B5.rq` (the reading "qualifies for every PFAS"; empty answer). `slm/answer_keys.json` was written before any scoring; its B3 gold file was first `proposed/B3.csv` and then `B3.csv` (byte-identical rows), nothing else changed.
- [x] **Step 3.** Method C: both answerers, 576 of 576 runs each, all executed and scored by 12:36 (Gemma job 3195649; Qwen jobs 3194354 and 3196667, cancelled at 11:47 when all runs existed; scoring jobs 3197424 to 3197427, 3198403 to 3198414, 3198416 to 3198431; second runs of timeouts also in 3199182 to 3199185).
- [x] **Step 4.** Method B (all 15 builds run by 08:43; S1 to S3 once on `qwen3.5-27b-r2-s3`: exact). `slm/port_query.py --all` wrote 110 queries, none by hand; labels and review points in `results/sparql_r2/REVIEW.md`. Control passed (third try, after the query form was corrected). **To do:** check the 15 per-build results arrived (`results/vs_human_r2/<builder>.json` has `B_rewritten_gold_queries`). S1 to S3 run once on `qwen3.5-27b-r2-s3` (`SAWGRAPH_ONLY=1`).
- [x] **Step 5.** Method A: `slm/align.py`, numbers in `results/vs_human_r2/<builder>.json` (`A_alignment`). A counterpart may be a reused term (for example `coso:ofDSSToxSubstance`).
- [x] **Step 6.** `results/COMPARISON_r2.md`, final at 12:37 (`slm/make_comparison.py`, `results/comparison_header_r2.md`): `complete: True`, commit `1e5bb7c`.
- [x] **Step 7.** `results/KG_STATS_r2.md` (`slm/kg_stats.py`, job 3196703, 96 seconds). Two earlier jobs were cancelled: a count of distinct triples over the whole graph and an `EXISTS` per substance did not finish in 21 and 17 minutes; both were replaced by cheaper queries.
- [x] **Step 8.** Round 2 ontologies in `submission/owl/` (`slm/make_submission_r2.py`; 23 files added, nothing removed; section added to `submission/README.md`), `results/AI_USE_r2.md`, `docs/deliverable3_checklist.md`.

If time runs short: Steps 2, 3 and 4 first, the 27B round 2 builds before 9B, 4B and the round 1 builds.

## Part 2 design notes (decided on 5 Dec)

- **Query execution (Steps 2, 3, 4):** `slm/run_queries.py`. One on-disk pyoxigraph store per graph under `/tmp/$USER_kg/<graph>` (base graph and ContaminOSO are loaded once per job into `_base_r2` and copied), four named graphs as in `slm/evaluate.py`, queries see their union. Each query runs in its own process, so one timeout applies to every query; a timeout or an error is recorded and counts as no answer. The human store has 10,586,467 quads, the number `results/metrics_r2/human.json` reports.
- **Gold comparison (Step 2):** `python slm/gold_compare.py` prints the table for `results/gold_r2/README.md` (gold CSVs against the `expected` block of `human.json`). It needs no graph and runs in seconds.
- **`B3.rq` comment "CHECK the exact IRI of code 322":** checked. The base graph and the evaluator use `http://w3id.org/fio/v1/naics#NAICS-322`, which is what the query's `naics:NAICS-322` expands to.
- **B5:** `B5.rq` reads the question as "one row per PFAS of the well, with the processes for that PFAS", so it returns rows (one per well and substance). The evaluator and the user's plan read it as "processes that qualify for every PFAS of the well", which is empty. Plan: keep `B5.rq` untouched, write `results/gold_r2/proposed/B5.rq` with the second reading and a one-line reason for its owner, use the proposed file as ground truth for B5 and say so in the README.
- **Answer keys (`slm/answer_keys.json`, to be written once, after the gold results are in and before anything is scored).** Planned columns and kinds:

  | Question | Answer columns | Compared as |
  |---|---|---|
  | S1 | `well` | SAWGraph IRI |
  | S2 | `distinctPFAS` | number |
  | S3 | `facility`, `industry` (may be empty) | SAWGraph IRIs, as pairs |
  | T1, T4, B1, B5 | `processName` | label string |
  | T2 | `maxRemoval`, `referenceNumber` | number, TDB reference number |
  | T3 | `substance`, `substanceName` | TDB compound name: a DSSTox IRI is replaced by the one TDB form the crosswalk gives for it (no IRI maps to two forms), otherwise the name is used |
  | B2, B3 | `substance` | DSSTox IRI |
  | B4 | `substance`, `medianPercentRemoval` | DSSTox IRI, number |

  Rules: an answer is the set of distinct tuples over the key columns; duplicates collapse (T2 returns its row twice); numbers compare by value, never by datatype; a build's own IRIs are never compared; result columns are matched to key columns by name ignoring case, and by position when the names differ but the count is the same. Scores: exact match of the set, precision, recall, F1; both empty scores 1; exactly one empty scores 0.
- **Method C prompt (Step 3):** shared part = question, definitions from `build_pack/competency_questions.md`, `build_pack/sawgraph_example.ttl`, prefix list, answer columns from the key. Build part = the build's `extension.ttl` and the triples of the same three TDB rows from its `tdb_data.ttl` (pick the rows through `row_nodes.json` in `results/work_r2/<graph>/<graph>/`). Syntax check inside the GPU job with pyoxigraph on an empty store (no graph). Thinking on for both models through `chat_template_kwargs: {"enable_thinking": true}`.

## Part 2 facts found so far

- `google/gemma-4-31B-it`: commit `842da3794eaa0b77d5f08bae87a17459d91ff475`, Apache 2.0, **not gated**, 62.6 GB, `Gemma4ForConditionalGeneration`, weights in bfloat16, context 262144. Its `generation_config.json` has temperature 1.0, top_p 0.95, top_k 64 (the values the prompt names).
- `google/gemma-4-26B-A4B-it` (fallback only): commit `4d7ae4984b7db7de8f8457170b3f1a419ee76d52`, Apache 2.0, not gated, 51.6 GB. Not downloaded.
- Gemma's chat template switches thinking on with the same request field as Qwen: `chat_template_kwargs: {"enable_thinking": true}` (default is off). vLLM 0.33.0 in the project environment has the model code (`gemma4*.py`) and a reasoning parser registered as `gemma4`.
- The serving check sends each request twice, once with `skip_special_tokens: false`, because it is not yet known which one separates Gemma's thinking from its answer cleanly.
- Gemma's thinking is separated from the answer in both variants of the serving check (default and `skip_special_tokens: false`); the driver uses the default.
- **pyoxigraph 0.5.13 parser:** it rejects a prefixed name with two or more dots in the local part (`kwgr:administrativeRegion.USA.23011`; one dot is accepted). Gold `S3.rq` fails on it, and an answerer that writes the county that way gets a syntax error back on every attempt.
- **pyoxigraph and `FILTER NOT EXISTS`:** evaluated once per row. Gold timings on the human graph, one query at a time, 64 GB: B1 2.9 s, B2 562.5 s, B3 4,793 s (proposed form 177.6 s), B4 17.9 s, B5 63.6 s (proposed 127.6 s), S1 2.6 s, S2 26.8 s, S3 proposed 0.02 s, T1 to T3 under 0.1 s, T4 350.8 s. One limit for B and C: 900 s.
- **The first two method B controls failed, and my first explanation was wrong.** Control 1 (job 3196001: 32 GB, nine queries at once) and control 2 (job 3196558: 96 GB, four at once) gave the same result: T1, T2, T3, B1, B4, B5 exact; T4, B2, B3 timed out at 900 s; B4 103 to 108 s (gold 18 s), B5 677 to 686 s (gold 128 s), T1 to T3 0.5 to 1.5 s (gold under 0.1 s). I first blamed memory (168 GB read from disk) and said so in commit `0673252` and in an earlier version of this file; the second control disproved that. **The cause was the form of the rewritten queries:** `slm/port_query.py` wrote a test "column = constant" as a variable plus a `FILTER` where the gold query has the constant in the triple pattern (`ext:hasScale ext:BenchScale`, `rdfs:label "GenX"`), and it dropped the `OPTIONAL` label line of B2, B3 and B4. Both give the same rows, but pyoxigraph plans them 3 to 18 times slower. Fixed at 08:00: constants stand in the triple pattern (the build's individual, or the literal typed as the build's mapping says), and the label line and ordering of B2, B3 and B4 are kept. Labels (expressible and so on) did not change for any build. Control 3 is job 3196882. The answerer scoring job that ran at the same time as control 1 (3196002, human graph, 32 GB, eight at once) was cancelled and its human-graph scores were redone by job 3196706 (`REDO=1`).
- **Scheduling:** a 12-CPU, 128 GB request got a start time two hours away and was withdrawn; 8 CPUs and 96 GB start within minutes. Start estimates of `squeue --start` were pessimistic by more than an hour.
- **B5 and empty answers:** the gold answer of B5 is empty, so "no answer" (timeout, error, no query) scores 1 by the rule "both empty = 1". B5 is therefore reported apart with its execution status, and in method B a question labelled "not expressible" scores 0 by rule (`slm/exec_answers.py`).
- **Alignment:** builds often reuse `coso:ofDSSToxSubstance` for the link from a row to its compound. The first version of `slm/align.py` looked for counterparts only among a build's own terms and reported the human `ofSubstance` as unmatched for those builds; fixed before anything was reported.

## Part 2 jobs

| Job | What | Submitted (MST) | Result |
|---|---|---|---|
| 3193935 | download `google/gemma-4-31B-it` (CPU, `sc028`) | 5 Dec 05:27 | running at 05:45 (49 of 62.6 GB) |
| 3193971 | Gemma serving check, two A100s, after 3193935 | 5 Dec 05:29 | pending (dependency) |
| 3194057 | gold queries on the human graph (`slm/jobs/gold_r2.sbatch`, CPU, `sc076`, 15 min per query) | 5 Dec 05:32 | running at 05:45; B1 3 rows in 2.9 s, B2 6 rows in 562 s, both agree with the evaluator; B3 running |
| 3194184 | gold queries B3, B4, B5, B2 again with two hours per query (`slm/jobs/gold_r2_long.sbatch`, `sc028`), into `results/work_r2/gold_long/` | 5 Dec 05:39 | running at 05:45 |
| 3194353 | Qwen3.5-27B answerer test: `human`, T1 and B2, seed 1 (one A100, `sg003`, 1 h limit) | 5 Dec 05:45 | server ready 05:51; **T1 run checked at 05:55 and correct end to end**: 9,760 prompt tokens, 5,852 output tokens of which 5,688 thinking, thinking separated from the answer, query parses on attempt 1 and returns `?processName`, 213 s; B2 run still going at 05:55. So the full run 3194354 may start by itself. |
| 3194354 | Qwen3.5-27B answerer, full run, starts only if 3194353 exits 0 | 5 Dec 05:45 | pending (dependency) |
| 3194389 | proposed B5 gold query, first form (two nested `NOT EXISTS`) | 5 Dec 05:48 | cancelled after 58 minutes without a result |
| 3193935, 3193971 | (update) | | download stalled at 49.8 GB: both cancelled |
| 3194057 | (update) | | finished: 10 of 12 ok, S3 syntax error, B3 timeout at 900 s |
| 3194184 | (update) | | finished: B3 11 rows in 4,793 s, B4, B5 and B2 as in the first run |
| 3194353, 3194354 | (update) | | test passed; full Qwen run started 05:56 on `sg003`, about 0.85 to 1.4 runs a minute |
| 3195387 | download `google/gemma-4-31B-it` again | 5 Dec 06:40 | done in 234 s, 62.6 GB |
| 3195388 | Gemma serving check, two A100s (`sg012`) | 5 Dec 06:40 | `SERVE CHECK OK` on the first attempt |
| 3195406 | proposed gold queries (B3, then a second form of B5) | 5 Dec 06:42 | B3 11 rows in 177.6 s; cancelled while B5 ran (form too slow) |
| 3195649 | Gemma answerer, full run, two A100s (`sg039`), 32 requests at a time | 5 Dec 06:59 | running; about 6 runs a minute |
| 3195832 | proposed S3 and B5 (third form of B5: counts) | 5 Dec 07:01 | S3 94 rows in 0.02 s; B5 0 rows in 127.6 s |
| 3195961 | graph statistics | 5 Dec 07:07 | cancelled after 21 minutes (distinct count over the whole graph) |
| 3196001 | method B control, 32 GB, nine queries at once | 5 Dec 07:09 | **failed**: T4, B2, B3 timed out; T1, T2, T3, B1, B4, B5 exact (see facts) |
| 3196002 | answerer scoring, human graph, 32 GB | 5 Dec 07:09 | cancelled at 07:28 (same conditions as 3196001); redo with `REDO=1` |
| 3196003 to 3196019 | per-build method B jobs behind 3196001 | 5 Dec 07:09 | cancelled, never ran |
| 3196475, 3196477 to 3196492 | control with 128 GB and its dependents | 5 Dec 07:28 | cancelled, never ran (start time two hours away) |
| 3196476 | method B control as a trial, sequential, 64 GB (`sc026`), into `results/work_r2/exec_trials/sequential/` | 5 Dec 07:28 | running at 07:45 |
| 3196493 | graph statistics, second version, 96 GB (`sc060`) | 5 Dec 07:29 | running at 07:45 |
| 3196558 | **method B control**, 96 GB, four queries at a time (`sc076`) | 5 Dec 07:35 | running at 07:45 |
| 3196560 to 3196574 | per-build method B jobs (`port-<builder>`), start if 3196558 exits 0 | 5 Dec 07:35 | pending |
| 3196575 | S1 to S3 once, on `qwen3.5-27b-r2-s1`, behind 3196558 | 5 Dec 07:35 | pending |
| 3196617 | duplicate control on the `htc` partition | 5 Dec 07:39 | cancelled at start |
| 3196667 | second Qwen answerer job, graphs in reverse order (`sg002`) | 5 Dec 07:43 | ran from 07:45; cancelled 11:47 together with 3194354, when all 576 runs existed and only duplicate requests were left |
| 3196476 | (update) sequential trial | | cancelled at 07:58 (no result; the cause was the query form) |
| 3196558 | (update) control 2 | | **failed** at 07:57 with the same timings as control 1 |
| 3196560 to 3196575 | (update) | | cancelled, never ran |
| 3196493 | (update) graph statistics, second version | | cancelled after 17 minutes (one `EXISTS` query per substance did not finish) |
| 3196703 | graph statistics, third version (`sc060`) | 5 Dec 07:46 | done in 96 s: `results/KG_STATS_r2.md` |
| 3196706 to 3196709 | answerer scoring: human (`REDO=1`), 27B round 2 graphs; four queries at a time | 5 Dec 07:46 | cancelled at 08:04 and restarted with eight at a time (scores already written are kept) |
| 3196882 | **method B control 3**, after the fix of `slm/port_query.py` (`sc100`) | 5 Dec 08:01 | **passed at 08:13**: 9 of 9 exact; T4 249 s, B2 473 s, B3 180 s, B4 18 s, B5 130 s |
| 3196883 to 3196898 | per-build jobs behind control 3, first submission | 5 Dec 08:01 | cancelled, resubmitted with `--kill-on-invalid-dep=yes` |
| 3197364 to 3197379 | per-build method B jobs and S1 to S3, behind control 3 | 5 Dec 08:03 | pending |
| 3197387 to 3197398 | answerer scoring stage 1, 12 graphs, after the Gemma job | 5 Dec 08:03 | pending |
| 3197399 | finisher 1 | 5 Dec 08:03 | pending |
| 3197400 to 3197420 | answerer scoring stage 2, 16 graphs, after both Qwen jobs | 5 Dec 08:03 | pending |
| 3197421 | finisher 2 | 5 Dec 08:03 | pending |
| 3197424 to 3197427 | answerer scoring: human, 27B round 2 graphs; eight queries at a time | 5 Dec 08:04 | done by 08:39 (the Qwen runs made later are scored in stage 2) |
| 3197364 to 3197379, 3197387 to 3197421 | (update) chain on `public` | | 3197364 and 3197365 ran; the rest was cancelled at 08:25 while pending (start times 09:02 to 10:34) and resubmitted on `htc` |
| 3199182 to 3199185 | method C: second run of the answerer queries that hit the limit, on human and the three 27B round 2 graphs, `htc` | 5 Dec 09:18 | done 09:38: 17 of 18 hit the limit again |
| 3199186 | finisher after 3198821 to 3198824: records the method B second runs, regenerates, commits, pushes | 5 Dec 09:18 | done 10:59, pushed `9be3b01` |
| 3198820 to 3198824 | supplementary: rewritten queries of 27b-r2-s1, 27b-s1, 27b-s2, 27b-s3, 9b-s3 with a 7,200 s limit (`TAG=limit2h`), `htc`, three hours each | 5 Dec 08:50 | done by 10:55 |
| 3198389 to 3198402 | per-build method B jobs (13 builds) and S1 to S3 once, `htc`, one hour each | 5 Dec 08:26 | all done by 08:43 |
| 3198403 to 3198414 | answerer scoring stage 1 (12 graphs), `htc`, after the Gemma job | 5 Dec 08:26 | pending |
| 3198415 | finisher 1, `htc` | 5 Dec 08:26 | pending |
| 3198416 to 3198431 | answerer scoring stage 2 (16 graphs), `htc`, after both Qwen jobs | 5 Dec 08:26 | ran 11:48 to 12:35, all exit 0 |
| 3198432 | finisher 2, `htc` | 5 Dec 08:26 | done 12:38: `complete: True`, pushed `1e5bb7c` |
