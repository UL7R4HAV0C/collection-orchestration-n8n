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

N8N_URL = os.environ.get("N8N_URL", "http://localhost:5679")

# Activation order matters: a workflow can only be published after the ones it calls.
ACTIVATION_ORDER = [
    "wf_next_cycle_monitor",       # no calls
    "wf_tele_rehab",               # calls next_cycle_monitor
    "wf_case_analysis",            # calls tele_rehab
    "wf_field_collection",         # calls case_analysis
    "wf_field_recommend",          # calls field_collection
    "wf_ocr_screenshot",           # calls field_recommend
    "wf_voice_bot_bounce",         # calls field_recommend
    "Orchestrator \u2014 Collections",  # calls the workflows above
    "wf_bounce_detection",         # calls the orchestrator
    "wf_pre_due_sms",
    "wf_pre_due_voice",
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
    resp, err = api_request("GET", "/api/v1/workflows?limit=250", api_key=api_key)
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

    # A workflow we expect but n8n does not have counts as a failure too.
    missing = [n for n in ACTIVATION_ORDER if n not in name_to_id]
    failed = []

    for name in to_activate:
        wf_id = name_to_id[name]
        _, err = api_request("POST", f"/api/v1/workflows/{wf_id}/activate", api_key=api_key)
        if err:
            print(f"  ✗  {name} — {err}")
            failed.append(name)
        else:
            print(f"  ✓  {name}")

    for name in missing:
        print(f"  ✗  {name} — not found in n8n (import it first: bash n8n/import.sh)")

    problems = len(failed) + len(missing)
    if problems:
        print(f"\n{problems} workflow(s) are not active.")
        sys.exit(1)
    print("\nDone. All workflows published and active.")


if __name__ == "__main__":
    main()
