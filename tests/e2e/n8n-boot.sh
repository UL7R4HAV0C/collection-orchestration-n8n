#!/bin/sh
# Entry point of the e2e n8n container.
#   1. start n8n once so that migrations run and the owner is created, then stop it
#   2. import credentials and workflows with the CLI, publish every workflow
#   3. start n8n for real
# A workflow that fails to import or publish is reported and skipped; the stack still starts.
set -u
LOG=/tmp/first-start.log

echo "[boot] first start (database migrations, owner)"
n8n start > "$LOG" 2>&1 &
pid=$!
i=0
until grep -q "Editor is now accessible" "$LOG" 2>/dev/null; do
  i=$((i + 1))
  if [ "$i" -gt 180 ] || ! kill -0 "$pid" 2>/dev/null; then
    echo "[boot] n8n did not come up on the first start"; tail -n 40 "$LOG"; exit 1
  fi
  sleep 1
done
kill "$pid"; wait "$pid" 2>/dev/null

echo "[boot] import credentials"
n8n import:credentials --input=/seed/creds.json || echo "[boot] credential import FAILED"

echo "[boot] import workflows"
for f in /seed/workflows/*.json; do
  n8n import:workflow --input="$f" > /tmp/import.log 2>&1 || { echo "[boot] import FAILED: $f"; tail -n 5 /tmp/import.log; }
done

echo "[boot] publish workflows"
n8n export:workflow --all --output=/tmp/all.json > /dev/null 2>&1
node -e '
const w = JSON.parse(require("fs").readFileSync("/tmp/all.json","utf8"));
for (const x of w) console.log(x.id);
' > /tmp/ids.txt
for id in $(cat /tmp/ids.txt); do
  n8n publish:workflow --id="$id" > /tmp/publish.log 2>&1 || { echo "[boot] publish FAILED: $id"; tail -n 5 /tmp/publish.log; }
done

echo "[boot] starting n8n"
touch /tmp/boot-done
exec n8n start
