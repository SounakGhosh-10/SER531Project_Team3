# Source this file in a job: it unpacks the environment to node-local disk and activates it.
# Falls back to the (slow) environment on /scratch when the tar file is not there.
LOCAL_VENV=/tmp/${USER}_slm_venv
VENV_TAR=/scratch/$USER/venvs/slm_local.tar
if [ -f "$VENV_TAR" ]; then
  (
    flock 9
    if [ ! -f "$LOCAL_VENV/.complete" ]; then
      echo "== unpacking $VENV_TAR to /tmp ($(date))"
      tar -xf "$VENV_TAR" -C /tmp && echo "== unpacked ($(date))"
    fi
  ) 9> /tmp/${USER}_slm_venv.lock
fi
if [ -f "$LOCAL_VENV/.complete" ]; then
  source "$LOCAL_VENV/bin/activate"
else
  echo "== WARNING: no local environment, using /scratch/$USER/venvs/slm"
  source /scratch/$USER/venvs/slm/bin/activate
fi
echo "== python: $(which python)"
