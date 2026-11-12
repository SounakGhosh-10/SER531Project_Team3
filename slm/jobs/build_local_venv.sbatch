#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J slm-venv
#SBATCH -c 8
#SBATCH --mem=32G
#SBATCH -t 0-02:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/build_local_venv_%j.log
# Build the Python environment on node-local disk and save it as ONE tar file on /scratch.
# Reason: /scratch (BeeGFS) is very slow for small files (a plain "import rdflib" took 30-90 s on
# 12 Nov), so jobs unpack this tar to local /tmp and run from there (slm/jobs/local_venv.sh).
# Same Python and the same package versions as /scratch/$USER/venvs/slm.
set -e
VENV=/tmp/${USER}_slm_venv
export UV_CACHE_DIR=/tmp/${USER}_uv_cache_$SLURM_JOB_ID
UV=/scratch/$USER/tools/bin/uv
hostname; date
mkdir -p "$VENV"
$UV venv --python /usr/bin/python3.12 --allow-existing "$VENV"
$UV pip install --python "$VENV/bin/python" "vllm==0.33.0" openai \
   "rdflib==7.6.0" "pyoxigraph==0.5.13" "owlready2==0.51" "networkx==3.7" "requests==2.34.2" huggingface_hub tokenizers
date
"$VENV/bin/python" -c "import vllm, torch, transformers, rdflib, pyoxigraph, owlready2, networkx; print('vllm', vllm.__version__, 'torch', torch.__version__, 'transformers', transformers.__version__, 'rdflib', rdflib.__version__, 'pyoxigraph', pyoxigraph.__version__, 'owlready2', owlready2.VERSION)"
$UV pip freeze --python "$VENV/bin/python" > /scratch/$USER/SER531Project/SER531Project_Team3/slm/requirements.lock.txt
date > "$VENV/.complete"
tar -cf /scratch/$USER/venvs/slm_local.tar.tmp -C /tmp "${USER}_slm_venv"
mv /scratch/$USER/venvs/slm_local.tar.tmp /scratch/$USER/venvs/slm_local.tar
ls -la /scratch/$USER/venvs/slm_local.tar
date; echo BUILD_OK
