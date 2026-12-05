#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J exec-answers
#SBATCH -c 8
#SBATCH --mem=96G
#SBATCH -t 0-06:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/exec_answers_%j.log
# Run and score queries on the combined graph of one or more builds (CPU only).
#   sbatch slm/jobs/exec_answers.sbatch answerer human qwen3.5-27b-r2-s1     # method C, both answerers
#   sbatch slm/jobs/exec_answers.sbatch ported qwen3.5-27b-r2-s1             # method B
# One time limit for every query: 900 s (slm/exec_answers.py). 96 GB, eight queries at a time (the two failed controls showed the same timings with nine and with four at a time).
# Optional: WORKERS=n (queries at a time), TAG=name (trial run into results/work_r2/exec_trials/), REDO=1
# (answerer mode: score again runs that already have a score).
# TIMEOUT=seconds only together with TAG (a supplementary trial; the result files keep the one 900 s limit):
#   sbatch -p htc -q public -t 0-03:00 --export=ALL,TAG=limit2h,TIMEOUT=7200 slm/jobs/exec_answers.sbatch ported qwen3.5-27b-r2-s1
# Positive control of method B (exit code 3 unless every gold answer is reproduced):
#   sbatch --export=ALL,REQUIRE_EXACT=1 slm/jobs/exec_answers.sbatch ported human
# S1 to S3 (no TDB term, same query text for every build), once on one build:
#   sbatch --export=ALL,SAWGRAPH_ONLY=1 slm/jobs/exec_answers.sbatch ported qwen3.5-27b-r2-s1
REPO_DIR=/scratch/sghos104/SER531Project/SER531Project_Team3
MODE=$1; shift
cd "$REPO_DIR"
source "$REPO_DIR/slm/jobs/local_venv.sh"
export PYTHONUNBUFFERED=1
# Each job builds its own copy of the graph store on the node (two jobs on one node must not share one)
# and removes that copy when it ends.
STORE=/tmp/${USER}_kg_${SLURM_JOB_ID}
trap 'rm -rf "$STORE"' EXIT
echo "== $(date) host=$(hostname) job=$SLURM_JOB_ID mode=$MODE graphs=$* store=$STORE"
RC=0
for G in "$@"; do
  python slm/exec_answers.py "$MODE" --graph "$G" --store-root "$STORE" ${REQUIRE_EXACT:+--require-exact} ${SAWGRAPH_ONLY:+--sawgraph-only} ${WORKERS:+--workers $WORKERS} ${TAG:+--tag $TAG} ${TIMEOUT:+--timeout $TIMEOUT} ${REDO:+--redo} || RC=$?
  rm -rf "$STORE/$G"
done
echo "== $(date) exit $RC"
exit $RC
