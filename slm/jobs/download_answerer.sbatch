#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J dl-answerer
#SBATCH -N 1
#SBATCH -c 8
#SBATCH --mem=16G
#SBATCH -t 0-04:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/download_answerer_%j.log
# Download one answerer model (slm/answerers.json) at its pinned commit into the HF_HOME the Qwen
# models use. Plain HTTPS (decision D4: the Xet server is unreachable from Sol nodes).
#   sbatch slm/jobs/download_answerer.sbatch gemma-4-31b
set +u
KEY=${1:-gemma-4-31b}
REPO_DIR=/scratch/sghos104/SER531Project/SER531Project_Team3
cd "$REPO_DIR"
source /scratch/$USER/venvs/slm/bin/activate
export HF_HOME=/scratch/$USER/hf_cache
export HF_HUB_DISABLE_XET=1
export PYTHONUNBUFFERED=1
echo "== $(date) host=$(hostname) job=$SLURM_JOB_ID key=$KEY"
df -h /scratch/$USER | tail -1
python - "$KEY" <<'PY'
import json, os, sys, time
from huggingface_hub import snapshot_download
a = json.load(open("slm/answerers.json"))[sys.argv[1]]
t = time.time()
last = None
for attempt in range(1, 6):
    try:
        p = snapshot_download(a["repo"], revision=a["revision"], max_workers=8)
        break
    except Exception as e:                       # network hiccup: the next call resumes
        last = e
        print(f"== attempt {attempt} failed: {type(e).__name__}: {str(e)[:400]}", flush=True)
        time.sleep(30)
else:
    raise SystemExit(f"download failed: {last}")
size = sum(os.path.getsize(os.path.join(p, f)) for f in os.listdir(p) if os.path.isfile(os.path.join(p, f)))
print(f"== done in {time.time()-t:.0f} s: {p}  {size/1e9:.1f} GB  files: {sorted(os.listdir(p))}")
PY
RC=$?
echo "== $(date) exit $RC"
exit $RC
