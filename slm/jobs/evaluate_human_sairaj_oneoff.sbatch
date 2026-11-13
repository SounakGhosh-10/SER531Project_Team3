#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J slm-eval
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-03:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/evaluate_%j.log
# One-off: score the build on origin/human-build-sairaj with the unchanged slm/evaluate.py.
# Same steps as slm/jobs/evaluate.sbatch, except that the metrics go to their own folder
# (so results/metrics/human.json is not overwritten) and results/RESULTS.md is not rebuilt.
REPO_DIR=/scratch/sghos104/SER531Project/SER531Project_Team3
SELF=/scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/evaluate_human_sairaj_oneoff.sbatch
cd "$REPO_DIR"
TRIED=${TRIED:-}
echo "== $(date) host=$(hostname) human-build-sairaj tried=$TRIED"
CODE=$(curl -s -m 30 -X POST -H "Content-Type: application/xml" --data-binary @slm/jobs/oops_probe.xml -o /dev/null -w "%{http_code}" https://oops.linkeddata.es/rest)
echo "== OOPS! probe from $(hostname -s): HTTP $CODE"
if [ "$CODE" != "200" ]; then
  TRIED="${TRIED:+$TRIED,}$(hostname -s)"
  N=$(echo "$TRIED" | tr ',' '\n' | wc -l)
  if [ "$N" -le 4 ]; then
    echo "== OOPS! not reachable here; resubmitting on another node (excluding $TRIED)"
    # TRIED holds commas, and --export splits its value on commas, so pass it through the environment.
    export TRIED
    sbatch --exclude="$TRIED" --export=ALL "$SELF"
    exit 0
  fi
  echo "== OOPS! not reachable on $N nodes; evaluating without it"
fi
module load openjdk-17.0.3_7-gcc-12.1.0
source "$REPO_DIR/slm/jobs/local_venv.sh"
export PYTHONUNBUFFERED=1
python slm/evaluate.py human --build-dir /scratch/sghos104/human-build-sairaj/builds/human --out-dir "$REPO_DIR/results/metrics_human-build-sairaj"
echo "== $(date) done"
