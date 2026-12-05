#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J kg-stats
#SBATCH -c 8
#SBATCH --mem=96G
#SBATCH -t 0-02:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/kg_stats_%j.log
# Step 7: statistics of the human combined graph. Writes results/KG_STATS_r2.md and results/kg_stats_r2.json.
REPO_DIR=/scratch/sghos104/SER531Project/SER531Project_Team3
cd "$REPO_DIR"
source "$REPO_DIR/slm/jobs/local_venv.sh"
export PYTHONUNBUFFERED=1
echo "== $(date) host=$(hostname) job=$SLURM_JOB_ID"
STORE=/tmp/${USER}_kg_${SLURM_JOB_ID}
trap 'rm -rf "$STORE"' EXIT
KG_STORE_ROOT=$STORE python slm/kg_stats.py
RC=$?
echo "== $(date) exit $RC"
exit $RC
