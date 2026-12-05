#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J exec-answers
#SBATCH -c 8
#SBATCH --mem=32G
#SBATCH -t 0-06:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/exec_answers_%j.log
# Run and score queries on the combined graph of one or more builds (CPU only).
#   sbatch slm/jobs/exec_answers.sbatch answerer human qwen3.5-27b-r2-s1     # method C, both answerers
#   sbatch slm/jobs/exec_answers.sbatch ported qwen3.5-27b-r2-s1             # method B
# One time limit for every query: 900 s (slm/exec_answers.py).
# Positive control of method B (exit code 3 unless every gold answer is reproduced):
#   sbatch --export=ALL,REQUIRE_EXACT=1 slm/jobs/exec_answers.sbatch ported human
REPO_DIR=/scratch/sghos104/SER531Project/SER531Project_Team3
MODE=$1; shift
cd "$REPO_DIR"
source "$REPO_DIR/slm/jobs/local_venv.sh"
export PYTHONUNBUFFERED=1
echo "== $(date) host=$(hostname) job=$SLURM_JOB_ID mode=$MODE graphs=$*"
RC=0
for G in "$@"; do
  python slm/exec_answers.py "$MODE" --graph "$G" ${REQUIRE_EXACT:+--require-exact} || RC=$?
done
echo "== $(date) exit $RC"
exit $RC
