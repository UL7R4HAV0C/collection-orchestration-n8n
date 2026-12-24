#!/bin/bash
# Import every workflow in n8n/workflows/ through the n8n REST API.
# Existing workflows (same name) are updated, new ones are created.
# After the first pass it fixes the Execute Workflow ids (scripts/fix_workflow_ids.py)
# and imports again if any id changed, so one run is enough.
# Run from the repo root: bash n8n/import.sh

set -e

N8N_URL="${N8N_URL:-http://localhost:5679}"
ENV_FILE=".env"
PY=$(command -v python3 || command -v python)
TMP_EXISTING=".n8n_tmp_existing.json"
TMP_PAYLOAD=".n8n_tmp_payload.json"
TMP_RESPONSE=".n8n_tmp_response.txt"
trap 'rm -f "$TMP_EXISTING" "$TMP_PAYLOAD" "$TMP_RESPONSE"' EXIT

if [ -z "$PY" ]; then echo "ERROR: python not found"; exit 1; fi
if [ ! -f "$ENV_FILE" ]; then
  echo "ERROR: .env file not found. Run from repo root."
  exit 1
fi

N8N_API_KEY=$(grep '^N8N_API_KEY=' "$ENV_FILE" | cut -d'=' -f2- | tr -d '\r')
if [ -z "$N8N_API_KEY" ] || [ "$N8N_API_KEY" = "replace_after_n8n_first_login" ]; then
  echo "ERROR: N8N_API_KEY not set in .env"
  exit 1
fi

import_all() {
  curl -s "$N8N_URL/api/v1/workflows?limit=250" \
    -H "X-N8N-API-KEY: $N8N_API_KEY" -H "Accept: application/json" > "$TMP_EXISTING"

  for file in n8n/workflows/*.json; do
    [ -f "$file" ] || continue
    echo -n "  -> $(basename "$file" .json) ... "

    # Keep only what the API accepts; also print the id of the workflow with the same name (empty if none)
    existing_id=$("$PY" - "$file" "$TMP_EXISTING" "$TMP_PAYLOAD" <<'PYEOF'
import json, sys
src, existing, payload = sys.argv[1:4]
with open(src, encoding='utf-8') as f:
    wf = json.load(f)
out = {k: wf[k] for k in ('name', 'nodes', 'connections', 'settings') if k in wf}
with open(payload, 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False)
with open(existing, encoding='utf-8') as f:
    data = json.load(f)
items = data if isinstance(data, list) else data.get('data', [])
print(next((w.get('id', '') for w in items if w.get('name') == wf.get('name')), ''))
PYEOF
)

    if [ -n "$existing_id" ]; then
      method=PUT; url="$N8N_URL/api/v1/workflows/$existing_id"; label=UPDATED
    else
      method=POST; url="$N8N_URL/api/v1/workflows"; label=CREATED
    fi
    http_code=$(curl -s -w "%{http_code}" -o "$TMP_RESPONSE" -X "$method" "$url" \
      -H "X-N8N-API-KEY: $N8N_API_KEY" \
      -H "Content-Type: application/json; charset=utf-8" \
      -d "@$TMP_PAYLOAD")
    if [ "$http_code" = "200" ] || [ "$http_code" = "201" ]; then
      echo "$label ($http_code)"
    else
      echo "FAILED (HTTP $http_code)"
      cat "$TMP_RESPONSE"
      echo ""
      FAILED=1
    fi
  done
}

FAILED=0
echo "Pass 1: importing workflows ..."
import_all

echo "Fixing sub-workflow ids ..."
rc=0
"$PY" scripts/fix_workflow_ids.py || rc=$?
if [ "$rc" = "10" ]; then
  echo "Pass 2: importing again with the fixed ids ..."
  import_all
elif [ "$rc" != "0" ]; then
  echo "ERROR: fix_workflow_ids.py failed (exit $rc). Fix the links it lists, then run this again."
  exit 1
fi

if [ "$FAILED" = "1" ]; then
  echo "Done, but some workflows failed to import."
  exit 1
fi
echo "Done. Next: python scripts/setup_n8n.py, then python scripts/activate_workflows.py"
