"""
delete_all_workflows.py

Deletes ALL workflows from n8n via the REST API.
Run this before re-importing to clean up duplicates.

Run from repo root:
  PowerShell: python scripts/delete_all_workflows.py
"""

import json
import os
import sys
import urllib.request
import urllib.error

N8N_URL = "http://localhost:5679"


def load_api_key():
    env_path = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".env"))
    with open(env_path) as f:
        for line in f:
            if line.startswith("N8N_API_KEY="):
                return line.strip().split("=", 1)[1]
    print("ERROR: N8N_API_KEY not found in .env")
    sys.exit(1)


def api_request(method, path, api_key):
    req = urllib.request.Request(
        f"{N8N_URL}{path}",
        headers={
            "X-N8N-API-KEY": api_key,
            "Accept": "application/json",
        },
        method=method,
    )
    try:
        with urllib.request.urlopen(req) as resp:
            body = resp.read()
            return json.loads(body) if body else {}, None
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}: {e.read().decode()}"
    except urllib.error.URLError as e:
        return None, f"Connection error: {e.reason}"


def main():
    api_key = load_api_key()

    # Fetch all workflows (paginated)
    print("Fetching workflows ...")
    all_workflows = []
    cursor = None
    while True:
        path = "/api/v1/workflows?limit=250" + (f"&cursor={cursor}" if cursor else "")
        resp, err = api_request("GET", path, api_key)
        if err:
            print(f"ERROR: {err}")
            sys.exit(1)
        items = resp if isinstance(resp, list) else resp.get("data", [])
        all_workflows.extend(items)
        cursor = resp.get("nextCursor") if isinstance(resp, dict) else None
        if not cursor:
            break

    if not all_workflows:
        print("No workflows found — nothing to delete.")
        return

    print(f"Found {len(all_workflows)} workflow(s) in {N8N_URL}. This cannot be undone.")
    if input('Type "delete" to delete them all: ').strip() != "delete":
        print("Nothing was deleted.")
        return

    deleted = 0
    for wf in all_workflows:
        wf_id = wf["id"]
        wf_name = wf.get("name", wf_id)
        _, err = api_request("DELETE", f"/api/v1/workflows/{wf_id}", api_key)
        if err:
            print(f"  ✗ {wf_name} — {err}")
        else:
            print(f"  ✓ {wf_name}")
            deleted += 1

    print(f"\nDeleted {deleted}/{len(all_workflows)} workflows.")


if __name__ == "__main__":
    main()
