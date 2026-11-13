# PROGRESS: Qwen3.5 build runs on Sol

Running log for the SLM side of the build experiment (`prompts/sol_slm_builds.md`). A fresh session should read this file first and resume from "Status".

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
