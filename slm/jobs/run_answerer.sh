#!/bin/bash
# Method C: start vLLM 0.33.0 for one answerer model (slm/answerers.json) the way the build jobs do
# (text only, bfloat16, no quantization), run slm/run_answerer.py over every loading graph, twelve
# questions and three seeds, stop. Called as: run_answerer.sh <answerer-key> <tensor-parallel-size>
# Extra arguments go to run_answerer.py (for a small test: --graphs human --questions T1 --seeds 1).
set +u
KEY=$1
TP=${2:-1}
shift 2
REPO_DIR=/scratch/sghos104/SER531Project/SER531Project_Team3
LOGS=$REPO_DIR/slm/jobs/logs
TAG=answerer_${KEY}_${SLURM_JOB_ID:-nojob}
cd "$REPO_DIR"
source "$REPO_DIR/slm/jobs/local_venv.sh"
export HF_HOME=/scratch/$USER/hf_cache
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export PYTHONUNBUFFERED=1
export VLLM_USE_FLASHINFER_SAMPLER=0      # as in run_model.sh (no nvcc on the GPU nodes)

J() { python -c "import json;print(json.load(open('slm/answerers.json'))['$KEY']['$1'])"; }
MODEL_REPO=$(J repo); MODEL_REV=$(J revision); PARSER=$(J reasoning_parser)
SNAPSHOT=$HF_HOME/hub/models--${MODEL_REPO//\//--}/snapshots/$MODEL_REV
MAX_LEN=$(python -c "import json;print(json.load(open('slm/config.json'))['max_model_len'])")
PORT=$(python -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')

LOCAL_MODEL=/tmp/${USER}_models/${MODEL_REPO//\//--}--$MODEL_REV
(
  flock 9
  if [ ! -f "$LOCAL_MODEL/.complete" ]; then
    echo "== $(date) copying weights to $LOCAL_MODEL"; df -h /tmp | tail -1
    mkdir -p "$LOCAL_MODEL"
    if ls "$SNAPSHOT" | xargs -P 6 -I{} cp -L "$SNAPSHOT/{}" "$LOCAL_MODEL/{}"; then
      date > "$LOCAL_MODEL/.complete"; echo "== $(date) copy done: $(du -sh "$LOCAL_MODEL" | cut -f1)"
    else
      echo "== $(date) copy FAILED"
    fi
  fi
) 9> /tmp/${USER}_model_${KEY}.lock
if [ -f "$LOCAL_MODEL/.complete" ]; then SERVE_PATH=$LOCAL_MODEL; else SERVE_PATH=$SNAPSHOT; echo "== WARNING: serving from /scratch"; fi

echo "== $(date) host=$(hostname) job=${SLURM_JOB_ID:-} key=$KEY tp=$TP port=$PORT serve_path=$SERVE_PATH"
echo "== model $MODEL_REPO @ $MODEL_REV"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
python -c "import vllm, torch, transformers; print('vllm', vllm.__version__, 'torch', torch.__version__, 'transformers', transformers.__version__)"

vllm serve "$SERVE_PATH" \
  --served-model-name "$MODEL_REPO" \
  --host 127.0.0.1 --port "$PORT" \
  --dtype bfloat16 \
  --max-model-len "$MAX_LEN" \
  --tensor-parallel-size "$TP" \
  --language-model-only \
  --reasoning-parser "$PARSER" \
  --generation-config vllm \
  --gpu-memory-utilization 0.92 \
  > "$LOGS/${TAG}_vllm.log" 2>&1 &
SERVER=$!
READY=0
for i in $(seq 1 240); do
  if curl -sf "http://127.0.0.1:$PORT/health" > /dev/null; then READY=1; break; fi
  if ! kill -0 $SERVER 2>/dev/null; then echo "== vLLM exited during start-up"; break; fi
  sleep 10
done
if [ $READY -ne 1 ]; then
  echo "== $(date) server not ready; last lines of its log:"; tail -60 "$LOGS/${TAG}_vllm.log"
  kill $SERVER 2>/dev/null
  exit 3
fi
echo "== $(date) server ready"; nvidia-smi --query-gpu=memory.used,memory.total --format=csv

python slm/run_answerer.py --answerer "$KEY" --base-url "http://127.0.0.1:$PORT/v1" --served-model "$MODEL_REPO" "$@" \
  > "$LOGS/${TAG}_runs.log" 2>&1
RC=$?
echo "== $(date) answerer runs finished (exit $RC)"; tail -n 3 "$LOGS/${TAG}_runs.log"
kill $SERVER 2>/dev/null; wait $SERVER 2>/dev/null
echo "== $(date) server stopped"
exit $RC
