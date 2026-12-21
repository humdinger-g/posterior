#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export POSTERIOR_PORT="${POSTERIOR_CHECK_PORT:-18729}"
url="http://127.0.0.1:$POSTERIOR_PORT/api/state"
if curl -s --noproxy '*' --max-time 2 "$url" >/dev/null; then
  echo "Choose a free POSTERIOR_CHECK_PORT. Existing session left untouched." >&2
  exit 1
fi
./run-local.sh &
server=$!
trap 'kill "$server" 2>/dev/null || true; wait "$server" || true' EXIT
count=0
until curl -sf --noproxy '*' "$url" >/dev/null; do
  kill -0 "$server"
  count=$((count+1))
  [ "$count" -lt 180 ] || exit 1
  sleep 1
done
py=.venv/bin/python
"$py" -B -m unittest -v
npm test
"$py" -B -m subnet.audit < demo/round.json
"$py" -B -m paper.information
"$py" -B -m paper.replay
"$py" -B -m subnet.deviations
"$py" -B -m subnet.experiments
"$py" -B -m subnet.audit < demo/testnet.json
"$py" -B -m subnet.audit < demo/market-testnet.json
"$py" -B -m subnet.reexecute
"$py" -B -m subnet.learning --full | cmp - demo/learning.json
node scripts/paper-check.mjs
node scripts/browser.mjs
