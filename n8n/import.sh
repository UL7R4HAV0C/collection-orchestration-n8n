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

N8N_API_KEY=$(grep '^N8N_API_KEY=' "$ENV_FILE" | cut -d'=' -f2)

if [ -z "$N8N_API_KEY" ] || [ "$N8N_API_KEY" = "replace_after_n8n_first_login" ]; then
  echo "ERROR: N8N_API_KEY not set in .env"
  exit 1
fi

echo "Importing workflows from n8n/workflows/ ..."

for file in n8n/workflows/*.json; do
  [ -f "$file" ] || continue
  name=$(basename "$file" .json)
  echo -n "  → $name ... "
  response=$(curl -s -o /dev/null -w "%{http_code}" -X POST \
    "$N8N_URL/api/v1/workflows" \
    -H "X-N8N-API-KEY: $N8N_API_KEY" \
    -H "Content-Type: application/json" \
    -d @"$file")
  if [ "$response" = "200" ] || [ "$response" = "201" ]; then
    echo "OK ($response)"
  else
    echo "FAILED (HTTP $response)"
  fi
done

echo "Done."
