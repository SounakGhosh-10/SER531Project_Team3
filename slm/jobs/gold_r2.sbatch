#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J gold-r2
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-02:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/gold_r2_%j.log
# Step 2 of prompts/sol_round2_vs_human.md: run the twelve gold queries of the human build,
# unchanged, on the human combined graph in pyoxigraph. Writes results/gold_r2/<ID>.csv and .json.
REPO_DIR=/scratch/sghos104/SER531Project/SER531Project_Team3
HUMAN=${1:-/scratch/sghos104/human-build-v2/builds/human}
cd "$REPO_DIR"
source "$REPO_DIR/slm/jobs/local_venv.sh"
export PYTHONUNBUFFERED=1
echo "== $(date) host=$(hostname) job=$SLURM_JOB_ID human=$HUMAN commit=$(git -C "$HUMAN" rev-parse HEAD)"
python slm/run_queries.py --graph human --queries "$HUMAN/queries" --out results/gold_r2 --timeout 900
RC=$?
echo "== $(date) exit $RC"
exit $RC
