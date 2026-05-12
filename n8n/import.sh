#!/bin/bash
# Import all n8n workflows from n8n/workflows/ via n8n REST API
# Run this on a fresh n8n instance to restore all workflows
# Usage: bash n8n/import.sh

set -e

N8N_URL="http://localhost:5678"
ENV_FILE=".env"

if [ ! -f "$ENV_FILE" ]; then
  echo "ERROR: .env file not found. Run from repo root."
  exit 1
fi

N8N_API_KEY=$(grep '^N8N_API_KEY=' "$ENV_FILE" | cut -d'=' -f2-)

if [ -z "$N8N_API_KEY" ] || [ "$N8N_API_KEY" = "replace_after_n8n_first_login" ]; then
  echo "ERROR: N8N_API_KEY not set in .env"
  exit 1
fi

if ! command -v jq &> /dev/null; then
  echo "ERROR: jq is required but not installed. Run: sudo apt install jq"
  exit 1
fi

echo "Importing workflows from n8n/workflows/ ..."

for file in n8n/workflows/*.json; do
  [ -f "$file" ] || continue
  name=$(basename "$file" .json)
  echo -n "  → $name ... "
  # Strip read-only fields that n8n 2.x API rejects (tags, staticData)
  payload=$(jq 'del(.tags, .staticData)' "$file")
  http_code=$(curl -s -w "%{http_code}" -o /tmp/n8n_import_response.txt -X POST \
    "$N8N_URL/api/v1/workflows" \
    -H "X-N8N-API-KEY: $N8N_API_KEY" \
    -H "Content-Type: application/json" \
    -d "$payload") || { echo "FAILED (curl error — is n8n running at $N8N_URL?)"; exit 1; }
  if [ "$http_code" = "200" ] || [ "$http_code" = "201" ]; then
    echo "OK ($http_code)"
  else
    echo "FAILED (HTTP $http_code)"
    cat /tmp/n8n_import_response.txt
    echo ""
  fi
done

echo "Done."
