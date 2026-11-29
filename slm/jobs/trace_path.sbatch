#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J slm-trace
#SBATCH -c 4
#SBATCH --mem=48G
#SBATCH -t 0-01:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/trace_path_%j.log
# Print the paths behind B3's hop counts for the given round 2-evaluated builds, in both searches.
#   sbatch slm/jobs/trace_path.sbatch qwen3.5-9b-r2-s3 qwen3.5-27b-r2-s1
REPO_DIR=/scratch/sghos104/SER531Project/SER531Project_Team3
cd "$REPO_DIR"
source "$REPO_DIR/slm/jobs/local_venv.sh"
export PYTHONUNBUFFERED=1
for B in "$@"; do
  python slm/trace_path.py "$B"
  python slm/trace_path.py "$B" --instance-only
done
echo "== $(date) done"
