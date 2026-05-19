#!/bin/bash
# Import all n8n workflows from n8n/workflows/ via n8n REST API
# Upserts by name: updates existing workflows, creates new ones.
# Run from repo root: bash n8n/import.sh

set -e

N8N_URL="http://localhost:5679"
ENV_FILE=".env"
TMP_EXISTING=".n8n_tmp_existing.json"
TMP_PAYLOAD=".n8n_tmp_payload.json"
TMP_RESPONSE=".n8n_tmp_response.txt"

if [ ! -f "$ENV_FILE" ]; then
  echo "ERROR: .env file not found. Run from repo root."
  exit 1
fi

N8N_API_KEY=$(grep '^N8N_API_KEY=' "$ENV_FILE" | cut -d'=' -f2-)

if [ -z "$N8N_API_KEY" ] || [ "$N8N_API_KEY" = "replace_after_n8n_first_login" ]; then
  echo "ERROR: N8N_API_KEY not set in .env"
  exit 1
fi

echo "Fetching existing workflows ..."
curl -s "$N8N_URL/api/v1/workflows?limit=250" \
  -H "X-N8N-API-KEY: $N8N_API_KEY" \
  -H "Accept: application/json" > "$TMP_EXISTING"

echo "Importing workflows from n8n/workflows/ ..."

for file in n8n/workflows/*.json; do
  [ -f "$file" ] || continue
  name=$(basename "$file" .json)
  echo -n "  → $name ... "

  # Strip read-only fields and write payload to temp file (UTF-8 throughout)
  python -c "
import json
with open('$file', encoding='utf-8') as f:
    wf = json.load(f)
wf.pop('tags', None)
wf.pop('staticData', None)
with open('$TMP_PAYLOAD', 'w', encoding='utf-8') as out:
    json.dump(wf, out, ensure_ascii=False)
"

  # Look up existing workflow ID by name
  existing_id=$(python -c "
import json
with open('$TMP_EXISTING', encoding='utf-8') as f:
    data = json.load(f)
with open('$TMP_PAYLOAD', encoding='utf-8') as f:
    wf = json.load(f)
wf_name = wf.get('name', '')
items = data if isinstance(data, list) else data.get('data', [])
for w in items:
    if w.get('name') == wf_name:
        print(w.get('id', ''))
        exit()
print('')
")

  if [ -n "$existing_id" ]; then
    http_code=$(curl -s -w "%{http_code}" -o "$TMP_RESPONSE" -X PUT \
      "$N8N_URL/api/v1/workflows/$existing_id" \
      -H "X-N8N-API-KEY: $N8N_API_KEY" \
      -H "Content-Type: application/json; charset=utf-8" \
      -d "@$TMP_PAYLOAD")
    if [ "$http_code" = "200" ] || [ "$http_code" = "201" ]; then
      echo "UPDATED ($http_code)"
    else
      echo "FAILED update (HTTP $http_code)"
      cat "$TMP_RESPONSE"
      echo ""
    fi
  else
    http_code=$(curl -s -w "%{http_code}" -o "$TMP_RESPONSE" -X POST \
      "$N8N_URL/api/v1/workflows" \
      -H "X-N8N-API-KEY: $N8N_API_KEY" \
      -H "Content-Type: application/json; charset=utf-8" \
      -d "@$TMP_PAYLOAD")
    if [ "$http_code" = "200" ] || [ "$http_code" = "201" ]; then
      echo "CREATED ($http_code)"
    else
      echo "FAILED create (HTTP $http_code)"
      cat "$TMP_RESPONSE"
      echo ""
    fi
  fi
done

echo "Done."
