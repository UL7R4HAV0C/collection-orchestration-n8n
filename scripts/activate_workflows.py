"""
activate_workflows.py

Publishes (activates) all n8n workflows via the REST API.
In n8n 2.x, "Publish" = making the workflow live for production.

Run from repo root:
  PowerShell: python scripts/activate_workflows.py
"""

import json
import os
import sys
import urllib.request
import urllib.error

N8N_URL = "http://localhost:5679"

# Activation order matters — sub-workflows must be active before callers
ACTIVATION_ORDER = [
    # Leaf workflows first (no sub-workflow dependencies)
    "wf_pre_due_sms",
    "wf_pre_due_voice",
    "wf_bounce_detection",
    "wf_voice_bot_bounce",
    "wf_ocr_screenshot",
    "wf_next_cycle_monitor",
    "wf_tele_rehab",        # called by wf_case_analysis
    "wf_case_analysis",     # called by wf_field_collection
    "wf_field_collection",  # called by wf_field_recommend
    "wf_field_recommend",   # called by Orchestrator
    "Orchestrator — Collections",  # last
]


def load_api_key():
    env_path = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".env"))
    with open(env_path) as f:
        for line in f:
            if line.startswith("N8N_API_KEY="):
                return line.strip().split("=", 1)[1]
    print("ERROR: N8N_API_KEY not found in .env")
    sys.exit(1)


def api_request(method, path, body=None, api_key=""):
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(
        f"{N8N_URL}{path}",
        data=data,
        headers={
            "X-N8N-API-KEY": api_key,
            "Content-Type": "application/json",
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

    # Fetch all workflows
    resp, err = api_request("GET", "/api/v1/workflows?limit=100", api_key=api_key)
    if err:
        print(f"ERROR: {err}")
        sys.exit(1)

    items = resp if isinstance(resp, list) else resp.get("data", [])
    name_to_id = {w["name"]: w["id"] for w in items}

    print(f"Found {len(items)} workflow(s). Activating in order ...\n")

    # Activate in defined order first, then any remaining
    ordered = [n for n in ACTIVATION_ORDER if n in name_to_id]
    remaining = [w["name"] for w in items if w["name"] not in ACTIVATION_ORDER]
    to_activate = ordered + remaining

    for name in to_activate:
        wf_id = name_to_id.get(name)
        if not wf_id:
            print(f"  ⚠️  {name} — not found in n8n, skipping")
            continue

        _, err = api_request("POST", f"/api/v1/workflows/{wf_id}/activate", api_key=api_key)
        if err:
            print(f"  ✗  {name} — {err}")
        else:
            print(f"  ✓  {name}")

    print("\nDone. All workflows published and active.")


if __name__ == "__main__":
    main()
