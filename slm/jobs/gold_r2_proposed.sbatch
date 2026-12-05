#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J gold-r2-proposed
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-06:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/gold_r2_proposed_%j.log
# Run the proposed gold queries (results/gold_r2/proposed/*.rq) on the human combined graph.
# Writes results/gold_r2/proposed/<ID>.csv and .json. Two hours per query. Optional arguments: the query files to run (default: all).
REPO_DIR=/scratch/sghos104/SER531Project/SER531Project_Team3
cd "$REPO_DIR"
source "$REPO_DIR/slm/jobs/local_venv.sh"
export PYTHONUNBUFFERED=1
echo "== $(date) host=$(hostname) job=$SLURM_JOB_ID"
python slm/run_queries.py --graph human --queries ${@:-results/gold_r2/proposed} --out results/gold_r2/proposed --timeout 7200
RC=$?
echo "== $(date) exit $RC"
exit $RC
