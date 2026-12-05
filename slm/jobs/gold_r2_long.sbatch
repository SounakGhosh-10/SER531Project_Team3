#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J gold-r2-long
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-10:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/gold_r2_long_%j.log
# Safety net for slm/jobs/gold_r2.sbatch: the four cross-source gold queries again with a
# two-hour limit per query, in case the 15-minute limit of the first job cuts one of them.
# Same graph, same unchanged query files. Writes results/work_r2/gold_long/ (not in git);
# a result is copied to results/gold_r2/ by hand only if the first job timed out on that query.
REPO_DIR=/scratch/sghos104/SER531Project/SER531Project_Team3
HUMAN=${1:-/scratch/sghos104/human-build-v2/builds/human}
cd "$REPO_DIR"
source "$REPO_DIR/slm/jobs/local_venv.sh"
export PYTHONUNBUFFERED=1
echo "== $(date) host=$(hostname) job=$SLURM_JOB_ID human=$HUMAN commit=$(git -C "$HUMAN" rev-parse HEAD)"
python slm/run_queries.py --graph human --queries "$HUMAN/queries/B3.rq" "$HUMAN/queries/B4.rq" "$HUMAN/queries/B5.rq" "$HUMAN/queries/B2.rq" \
  --out results/work_r2/gold_long --timeout 7200
RC=$?
echo "== $(date) exit $RC"
exit $RC
