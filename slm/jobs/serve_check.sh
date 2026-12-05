#!/bin/bash
# Serving check for one answerer model (slm/answerers.json): start vLLM 0.33.0 the way the build
# jobs do (text only, bfloat16, no quantization), send two small chat requests with thinking on,
# save the raw answers, stop. Called as: serve_check.sh <answerer-key> <tensor-parallel-size>
set +u
KEY=$1
TP=${2:-1}
REPO_DIR=/scratch/sghos104/SER531Project/SER531Project_Team3
LOGS=$REPO_DIR/slm/jobs/logs
TAG=serve_check_${KEY}_${SLURM_JOB_ID:-nojob}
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

python - "$KEY" "$PORT" "$MODEL_REPO" "$LOGS/${TAG}_answers.json" <<'PY'
import json, sys, time, urllib.request
key, port, model, out = sys.argv[1:5]
a = json.load(open("slm/answerers.json"))[key]
samp = a["sampling"] if isinstance(a["sampling"], dict) else {"temperature": 0.6, "top_p": 0.95, "top_k": 20}
msg = ("Write one SPARQL SELECT query that returns every ?s whose rdfs:label is \"PFOS\". "
       "Return only the query, in one fenced code block.")
res = {}
for name, extra in (("default", {}), ("keep_special_tokens", {"skip_special_tokens": False})):
    body = {"model": model, "messages": [{"role": "user", "content": msg}], "max_tokens": 4096, "seed": 1,
            "chat_template_kwargs": {"enable_thinking": True}, **samp, **extra}
    t = time.time()
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        r = json.load(urllib.request.urlopen(req, timeout=900))
        m = r["choices"][0]["message"]
        res[name] = {"seconds": round(time.time() - t, 1), "usage": r.get("usage"),
                     "finish_reason": r["choices"][0].get("finish_reason"),
                     "message_keys": sorted(k for k, v in m.items() if v),
                     "content": m.get("content"),
                     "reasoning": m.get("reasoning_content") or m.get("reasoning")}
    except Exception as e:
        res[name] = {"error": f"{type(e).__name__}: {e}"}
    print("==", name, json.dumps({k: (v if k not in ("content", "reasoning") else (v or "")[:600]) for k, v in res[name].items()}, indent=1))
json.dump(res, open(out, "w"), indent=1)
ok = all("error" not in v and v.get("content") for v in res.values())
print("== SERVE CHECK", "OK" if ok else "FAILED")
sys.exit(0 if ok else 4)
PY
RC=$?
kill $SERVER 2>/dev/null; wait $SERVER 2>/dev/null
echo "== $(date) server stopped, exit $RC"
exit $RC
