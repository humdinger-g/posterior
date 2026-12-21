#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/uvicorn ]; then
  uv venv --python 3.12
  uv pip install -r requirements.lock
fi
if [ ! -d node_modules/ganache ]; then
  npm ci --ignore-scripts --no-audit --no-fund
fi
exec .venv/bin/python -B -m uvicorn subnet.server:app --host 127.0.0.1 --port "${POSTERIOR_PORT:-8729}"
