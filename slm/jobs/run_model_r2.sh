#!/bin/bash
# Round 2 copy of run_model.sh (same commands; only the builder ids and log tag carry "-r2").
# Shared body of the per-model Slurm jobs: start vLLM, wait for /health, run the three seeds
# concurrently, stop the server. Called as: run_model_r2.sh <size> <tensor-parallel-size>
set +u
SIZE=$1
TP=${2:-1}
REPO_DIR=/scratch/sghos104/SER531Project/SER531Project_Team3

LOGS=$REPO_DIR/slm/jobs/logs
TAG=qwen3.5-${SIZE}-r2_${SLURM_JOB_ID:-nojob}

cd "$REPO_DIR"
module load openjdk-17.0.3_7-gcc-12.1.0
source "$REPO_DIR/slm/jobs/local_venv.sh"
export HF_HOME=/scratch/$USER/hf_cache
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export PYTHONUNBUFFERED=1
# vLLM's start-up profiling run otherwise tries to JIT-compile FlashInfer's top-k/top-p sampling
# kernel, which needs nvcc (not on the GPU nodes) and aborts the engine. With the switch off vLLM
# uses its PyTorch sampler. Requests with an explicit seed (all of ours) use that sampler anyway.
export VLLM_USE_FLASHINFER_SAMPLER=0

MODEL_REPO=$(python -c "import json;print(json.load(open('slm/models.json'))['$SIZE']['repo'])")
MODEL_REV=$(python -c "import json;print(json.load(open('slm/models.json'))['$SIZE']['revision'])")
SNAPSHOT=$HF_HOME/hub/models--${MODEL_REPO//\//--}/snapshots/$MODEL_REV
MAX_LEN=$(python -c "import json;print(json.load(open('slm/config.json'))['max_model_len'])")
PORT=$(python -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')

# Copy the weights to node-local disk first. Loading safetensors straight from /scratch (BeeGFS)
# took more than 10 minutes for the 4 GB 2B checkpoint on 12 Nov; a sequential copy runs at
# 100+ MB/s. Same files, same commit; only the place they are read from changes.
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
) 9> /tmp/${USER}_model_${SIZE}.lock
if [ -f "$LOCAL_MODEL/.complete" ]; then SERVE_PATH=$LOCAL_MODEL; else SERVE_PATH=$SNAPSHOT; echo "== WARNING: serving from /scratch"; fi

echo "== $(date) host=$(hostname) job=${SLURM_JOB_ID:-} size=$SIZE tp=$TP port=$PORT serve_path=$SERVE_PATH"
echo "== model $MODEL_REPO @ $MODEL_REV"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
java -version 2>&1 | head -1
python -c "import vllm, torch, transformers; print('vllm', vllm.__version__, 'torch', torch.__version__, 'transformers', transformers.__version__)"

# Text-only serving (--language-model-only), thinking separated by the qwen3 reasoning parser,
# full precision (bfloat16, no quantization). --generation-config vllm keeps the server from
# applying a repo's generation_config.json on its own: the driver sends the sampling parameters
# explicitly with every request, the same for every model.
vllm serve "$SERVE_PATH" \
  --served-model-name "$MODEL_REPO" \
  --host 127.0.0.1 --port "$PORT" \
  --dtype bfloat16 \
  --max-model-len "$MAX_LEN" \
  --tensor-parallel-size "$TP" \
  --language-model-only \
  --reasoning-parser qwen3 \
  --generation-config vllm \
  --gpu-memory-utilization 0.92 \
  > "$LOGS/${TAG}_vllm.log" 2>&1 &
SERVER=$!

READY=0
for i in $(seq 1 360); do          # up to 60 minutes: weights load from /scratch
  if curl -sf "http://127.0.0.1:$PORT/health" > /dev/null; then READY=1; break; fi
  if ! kill -0 $SERVER 2>/dev/null; then echo "== vLLM exited during start-up"; break; fi
  sleep 10
done
if [ $READY -ne 1 ]; then
  echo "== $(date) server not ready; last lines of its log:"; tail -40 "$LOGS/${TAG}_vllm.log"
  kill $SERVER 2>/dev/null
  exit 3
fi
echo "== $(date) server ready"

PIDS=()
for SEED in 1 2 3; do
  python slm/run_build.py "qwen3.5-${SIZE}-r2-s${SEED}" --base-url "http://127.0.0.1:$PORT/v1" \
    --served-model "$MODEL_REPO" --tensor-parallel "$TP" > "$LOGS/${TAG}_s${SEED}.log" 2>&1 &
  PIDS+=($!)
done
RC=0
for P in "${PIDS[@]}"; do wait "$P" || RC=$?; done
echo "== $(date) builds finished (worst exit code $RC)"
tail -n 3 "$LOGS/${TAG}"_s*.log

kill $SERVER 2>/dev/null
wait $SERVER 2>/dev/null
echo "== $(date) server stopped"
exit $RC
