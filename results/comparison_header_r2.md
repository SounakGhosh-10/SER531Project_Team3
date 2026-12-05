# Every Qwen build against the human build (round 2)

In round 2 the human build (`human-build-v2`, commit `39a55ce`) is the ground truth and no longer a contestant. Every Qwen3.5 build that loads, from round 2 (built for twelve questions) and from round 1 (built for six), is compared with it in three ways:

- **A. Alignment.** Do the classes and properties of the build correspond to those of the human ontology?
- **B. Rewritten gold queries.** The human team's gold query for a question, with the human terms swapped for the build's terms by a script: does it return the human build's answer on the build's graph?
- **C. LLM answerer.** A language model that sees only the question, the build's ontology and three example rows writes its own query: does it return the human build's answer?

This file reports numbers only and draws no conclusions about the research questions. It gives counts and scores; no significance test was run.

- **Ground truth.** The answers of the human team's twelve gold queries on the human combined graph, in pyoxigraph (`results/gold_r2/`, with the comparison against the evaluator's own expected answers in `results/gold_r2/README.md`: 12 of 12 agree). Three of the twelve needed care: `S3.rq` does not parse in pyoxigraph and `B5.rq` answers a different reading of the question, so their ground truth comes from the corrected files in `results/gold_r2/proposed/`; `B3.rq` is used unchanged but needs 80 minutes.
- **Scoring.** One answer key for B and C, written before anything was scored (`slm/answer_keys.json`, `slm/score_answers.py`). An answer is a set of rows. SAWGraph and DSSTox IRIs are compared as they are, TDB-side things by label or reference number, numbers by value. Exact match is 1 when the two sets are equal. Precision, recall and F1 are over rows. Two empty sets score 1; one empty set against a non-empty one scores 0.
- **Graphs.** The human graph and each build's graph are loaded the same way: `base/maine_base_r2.nt.gz`, the ContaminOSO files, the build's `extension.ttl` and the TDB rows as the shared loader wrote them from the build's `mapping.json`. 15 of the 24 Qwen builds load. The human graph is run through B and C as the control.
- **Time limit.** 900 seconds per query in B and C, the limit the gold queries were first run with (`slm/exec_answers.py`). The time a query takes depends on the node the job lands on, so a query that hit the limit was run once more, with the same text; the second run counts if it finished within the same 900 seconds, and such cells are marked `§`. A query that needed more than 900 seconds twice counts as no answer.
- **Builders.** `27b-r2-s1` stands for `qwen3.5-27b-r2-s1` (round 2); `27b-s1` for `qwen3.5-27b-s1` (round 1).
- **Regenerate this file:** `python slm/make_comparison.py`. How the runs were made, with job numbers: `PROGRESS.md`, "Round 2, part 2".

## Limits that apply to every graph alike

- **pyoxigraph's parser rejects a prefixed name with two dots in its local part**, such as `kwgr:administrativeRegion.USA.23011`, the county in S3. This is valid SPARQL. The answerer is told the parser's error message and nothing else, so an answerer that keeps the prefixed form can use all three attempts on it. The gold query for S3 writes the IRI in full for the same reason.
- **`FILTER NOT EXISTS` is slow in pyoxigraph**: the gold queries for B2 and T4 need 562 and 351 seconds on the human graph. A query of the same shape on a larger or differently shaped build can pass the 900-second limit and then counts as no answer.
- **B5 has an empty answer.** Any run without a usable answer therefore matches it. B5 is kept out of every total and shown with its execution status.
- **A never-loaded build has no graph**, so none of the three methods can be applied to it.
