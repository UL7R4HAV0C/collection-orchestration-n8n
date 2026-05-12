"""
assign_credentials.py

Automatically assigns the correct credentials to all n8n workflow nodes.

What it does:
  1. Fetches all credentials from n8n API → builds name → real ID map
  2. Fetches all workflows
  3. For each workflow node that has a credential placeholder, replaces the ID
  4. PUTs the updated workflow back to n8n

Run from repo root:
  PowerShell: python scripts/assign_credentials.py
"""

import json
import os
import sys
import urllib.request
import urllib.error

# ── Config ──────────────────────────────────────────────────────────────────

N8N_URL = "http://localhost:5678"

def load_api_key():
    env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
    env_path = os.path.normpath(env_path)
    if not os.path.exists(env_path):
        print("ERROR: .env file not found. Run from repo root.")
        sys.exit(1)
    with open(env_path) as f:
        for line in f:
            if line.startswith("N8N_API_KEY="):
                key = line.strip().split("=", 1)[1]
                if key in ("replace_after_n8n_first_login", ""):
                    print("ERROR: N8N_API_KEY not set in .env")
                    sys.exit(1)
                return key
    print("ERROR: N8N_API_KEY not found in .env")
    sys.exit(1)


# ── HTTP helpers ─────────────────────────────────────────────────────────────

def api_get(path, api_key):
    req = urllib.request.Request(
        f"{N8N_URL}{path}",
        headers={"X-N8N-API-KEY": api_key, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def api_put(path, body, api_key):
    data = json.dumps(body).encode()
    req = urllib.request.Request(
        f"{N8N_URL}{path}",
        data=data,
        headers={"X-N8N-API-KEY": api_key, "Content-Type": "application/json"},
        method="PUT",
    )
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read()), None
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}: {e.read().decode()}"


# ── Credential resolution ─────────────────────────────────────────────────────

def build_credential_map(api_key):
    """
    Returns dict: credential_name -> {"id": real_id, "name": name}
    e.g. {"Collections Postgres": {"id": "abc123", "name": "Collections Postgres"}}
    """
    resp = api_get("/api/v1/credentials", api_key)
    creds = resp.get("data", [])
    mapping = {}
    for c in creds:
        mapping[c["name"]] = {"id": c["id"], "name": c["name"]}
    return mapping


def patch_node_credentials(node, cred_map):
    """
    Replaces placeholder credential IDs in a node with real IDs from n8n.
    Returns True if any credential was patched.
    """
    node_creds = node.get("credentials")
    if not node_creds:
        return False

    patched = False
    for cred_type, cred_ref in node_creds.items():
        cred_name = cred_ref.get("name")
        if not cred_name:
            continue
        if cred_name in cred_map:
            real = cred_map[cred_name]
            if cred_ref.get("id") != real["id"]:
                cred_ref["id"] = real["id"]
                patched = True
        else:
            print(f"    ⚠️  Credential '{cred_name}' not found in n8n — skipping")
    return patched


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    api_key = load_api_key()
    print(f"Connecting to n8n at {N8N_URL} ...\n")

    # 1. Build credential map
    print("Fetching credentials from n8n ...")
    try:
        cred_map = build_credential_map(api_key)
    except Exception as e:
        print(f"ERROR fetching credentials: {e}")
        sys.exit(1)

    if not cred_map:
        print("No credentials found in n8n. Did you create them in Settings → Credentials?")
        sys.exit(1)

    print(f"Found {len(cred_map)} credential(s):")
    for name in sorted(cred_map):
        print(f"  ✓ {name}  (id={cred_map[name]['id']})")
    print()

    # 2. Fetch all workflows
    print("Fetching workflows ...")
    try:
        resp = api_get("/api/v1/workflows", api_key)
    except Exception as e:
        print(f"ERROR fetching workflows: {e}")
        sys.exit(1)

    workflows = resp.get("data", [])
    print(f"Found {len(workflows)} workflow(s).\n")

    # 3. Patch credentials in each workflow
    updated = 0
    skipped = 0

    for wf in workflows:
        wf_id = wf["id"]
        wf_name = wf["name"]
        nodes = wf.get("nodes", [])
        workflow_patched = False

        print(f"[{wf_name}]")

        for node in nodes:
            node_name = node.get("name", "?")
            if patch_node_credentials(node, cred_map):
                print(f"  ✓ Patched credentials in node: {node_name}")
                workflow_patched = True

        if workflow_patched:
            # Strip read-only fields before PUT
            wf.pop("tags", None)
            wf.pop("staticData", None)

            result, err = api_put(f"/api/v1/workflows/{wf_id}", wf, api_key)
            if err:
                print(f"  ✗ Failed to update workflow: {err}")
            else:
                print(f"  → Workflow updated successfully.")
                updated += 1
        else:
            print(f"  → No credential changes needed.")
            skipped += 1

        print()

    # 4. Summary
    print("─" * 50)
    print(f"Done. {updated} workflow(s) updated, {skipped} already correct.")
    print()
    print("Next: open each workflow in n8n UI, check nodes are showing credentials")
    print("correctly, then fill in REPLACE_WITH_* placeholders (phone numbers, bucket name).")


if __name__ == "__main__":
    main()
