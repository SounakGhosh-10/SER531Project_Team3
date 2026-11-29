#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J slm-eval-r2
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-03:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/evaluate_r2_%j.log
# Round 2: evaluate one or more builds on the twelve questions with base/maine_base_r2.nt.gz
# (CPU only), then rebuild results/RESULTS_r2.md. Writes results/metrics_r2/, never results/metrics/.
#   sbatch slm/jobs/evaluate_r2.sbatch qwen3.5-9b-r2-s1 qwen3.5-9b-r2-s2 qwen3.5-9b-r2-s3
#   sbatch slm/jobs/evaluate_r2.sbatch qwen3.5-9b-s1          # a round 1 build on the twelve questions
#   sbatch slm/jobs/evaluate_r2.sbatch human /scratch/$USER/human-build-v2/builds/human
#
# Only some Sol nodes can reach the OOPS! service. If this node cannot, the job resubmits itself
# to a different node (up to 8 times); after that it runs anyway and OOPS! reads "n/a".
REPO_DIR=/scratch/sghos104/SER531Project/SER531Project_Team3
cd "$REPO_DIR"
TRIED=${TRIED:-}
echo "== $(date) host=$(hostname) args=$* tried=$TRIED"
CODE=$(curl -s -m 30 -X POST -H "Content-Type: application/xml" --data-binary @slm/jobs/oops_probe.xml -o /dev/null -w "%{http_code}" https://oops.linkeddata.es/rest)
echo "== OOPS! probe from $(hostname -s): HTTP $CODE"
# NO_OOPS_HOP=1 (with --export=ALL,NO_OOPS_HOP=1) skips the node hopping: use it when the service
# itself is down (HTTP 503 from every node), and fill OOPS! in later with slm/oops_fill.py.
if [ "$CODE" != "200" ] && [ -z "$NO_OOPS_HOP" ]; then
  TRIED="${TRIED:+$TRIED,}$(hostname -s)"
  N=$(echo "$TRIED" | tr ',' '\n' | wc -l)
  if [ "$N" -le 8 ]; then
    echo "== OOPS! not reachable here; resubmitting on another node (excluding $TRIED)"
    # TRIED holds commas, and --export splits its value on commas, so pass it through the environment.
    export TRIED
    sbatch --exclude="$TRIED" --export=ALL slm/jobs/evaluate_r2.sbatch "$@"
    exit 0
  fi
  echo "== OOPS! not reachable on $N nodes; evaluating without it"
fi
module load openjdk-17.0.3_7-gcc-12.1.0
source "$REPO_DIR/slm/jobs/local_venv.sh"
export PYTHONUNBUFFERED=1
if [ "$1" = "human" ]; then
  python slm/evaluate.py human --round 2 --build-dir "${2:-/scratch/$USER/human-build-v2/builds/human}"
else
  for B in "$@"; do
    echo "== $(date) $B"
    python slm/evaluate.py "$B" --round 2 || echo "== evaluate failed for $B"
  done
fi
if [ -f slm/make_results_r2.py ]; then python slm/make_results_r2.py; fi
echo "== $(date) done"
