"""
assign_credentials.py

Automatically assigns the correct credentials to all n8n workflow nodes.

Verified against n8n REST API docs (context7: /n8n-io/n8n-docs):
  GET  /api/v1/credentials      → list credentials (response: {data: []} or [...])
  GET  /api/v1/workflows        → list workflow summaries (no nodes in list response)
  GET  /api/v1/workflows/{id}   → full workflow with nodes
  PUT  /api/v1/workflows/{id}   → update workflow (requires name, nodes, connections, settings)

Run from repo root:
  PowerShell: python scripts/assign_credentials.py
"""

import json
import os
import sys
import urllib.request
import urllib.error

N8N_URL = "http://localhost:5679"


# ── Config ────────────────────────────────────────────────────────────────────

def load_api_key():
    env_path = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".env"))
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


# ── HTTP helpers ──────────────────────────────────────────────────────────────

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
            return json.loads(resp.read()), None
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}: {e.read().decode()}"
    except urllib.error.URLError as e:
        return None, f"Connection error: {e.reason}"


def paginated_get(path, api_key):
    """Fetch all pages for a list endpoint that uses nextCursor pagination."""
    results = []
    cursor = None
    while True:
        url = path + (f"?cursor={cursor}" if cursor else "")
        resp, err = api_request("GET", url, api_key=api_key)
        if err:
            raise RuntimeError(f"GET {url} failed: {err}")
        # Handle both {data: [...]} and [...] response formats
        if isinstance(resp, list):
            results.extend(resp)
            break
        elif isinstance(resp, dict):
            results.extend(resp.get("data", []))
            cursor = resp.get("nextCursor")
            if not cursor:
                break
    return results


# ── Credential patching ───────────────────────────────────────────────────────

def build_credential_map(api_key):
    """Returns {credential_name: {"id": real_id, "name": name}}"""
    creds = paginated_get("/api/v1/credentials", api_key)
    return {c["name"]: {"id": c["id"], "name": c["name"]} for c in creds}


def patch_node_credentials(node, cred_map):
    """Replaces placeholder credential IDs with real IDs. Returns True if changed."""
    node_creds = node.get("credentials")
    if not node_creds:
        return False
    patched = False
    for cred_type, cred_ref in node_creds.items():
        name = cred_ref.get("name")
        if not name:
            continue
        if name in cred_map:
            real_id = cred_map[name]["id"]
            if cred_ref.get("id") != real_id:
                cred_ref["id"] = real_id
                patched = True
        else:
            print(f"      ⚠️  Credential '{name}' not found in n8n — skipping")
    return patched


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    api_key = load_api_key()
    print(f"n8n: {N8N_URL}\n")

    # 1. Build credential map
    print("Fetching credentials ...")
    try:
        cred_map = build_credential_map(api_key)
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    if not cred_map:
        print("No credentials found. Create them in n8n UI → Settings → Credentials first.")
        sys.exit(1)

    print(f"Found {len(cred_map)} credential(s):")
    for name in sorted(cred_map):
        print(f"  ✓ {name}  (id={cred_map[name]['id']})")
    print()

    # 2. List all workflows (summary only — docs confirm list endpoint omits nodes)
    print("Fetching workflow list ...")
    try:
        summaries = paginated_get("/api/v1/workflows", api_key)
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)
    print(f"Found {len(summaries)} workflow(s).\n")

    updated = 0
    skipped = 0

    for summary in summaries:
        wf_id = summary["id"]
        wf_name = summary["name"]
        print(f"[{wf_name}]")

        # 3. Fetch full workflow (nodes not included in list response per API docs)
        full_wf, err = api_request("GET", f"/api/v1/workflows/{wf_id}", api_key=api_key)
        if err:
            print(f"  ✗ Could not fetch full workflow: {err}\n")
            continue

        nodes = full_wf.get("nodes", [])
        workflow_patched = False

        for node in nodes:
            node_name = node.get("name", "?")
            if patch_node_credentials(node, cred_map):
                print(f"  ✓ Patched: {node_name}")
                workflow_patched = True

        if not workflow_patched:
            print("  → No credential changes needed.")
            skipped += 1
            print()
            continue

        # 4. PUT updated workflow back (docs require name, nodes, connections, settings)
        payload = {
            "name": full_wf["name"],
            "nodes": full_wf["nodes"],
            "connections": full_wf.get("connections", {}),
            "settings": full_wf.get("settings", {}),
        }

        _, err = api_request("PUT", f"/api/v1/workflows/{wf_id}", body=payload, api_key=api_key)
        if err:
            print(f"  ✗ Failed to update: {err}")
        else:
            print(f"  → Workflow updated.")
            updated += 1
        print()

    print("─" * 50)
    print(f"Done. {updated} updated, {skipped} already correct.")
    if updated > 0:
        print("\nNext: fill in REPLACE_WITH_* placeholders in each workflow node")
        print("(phone numbers, S3 bucket name) — those can't be automated.")


if __name__ == "__main__":
    main()
