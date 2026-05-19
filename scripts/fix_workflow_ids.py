"""
fix_workflow_ids.py

Updates Execute Workflow node references in all workflow JSON files
to match the current n8n workflow IDs (which change on every fresh import).

Run this after a fresh import whenever activation fails with
"references workflow X which is not published".

Run from repo root:
  PowerShell: python scripts/fix_workflow_ids.py
"""

import json
import os
import sys
import glob
import urllib.request
import urllib.error

N8N_URL = "http://localhost:5679"
WORKFLOWS_DIR = "n8n/workflows"

# Maps Execute Workflow node names → target workflow name in n8n
# "Call wf_X" nodes are handled automatically; only "Trigger *" nodes need explicit mapping
TRIGGER_NODE_MAP = {
    "Trigger Field Collection": "wf_field_collection",
    "Trigger Case Analysis":    "wf_case_analysis",
    "Trigger Tele Rehab":       "wf_tele_rehab",
    "Trigger Next Cycle":       "wf_next_cycle_monitor",
}


def load_api_key():
    env_path = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".env"))
    with open(env_path) as f:
        for line in f:
            if line.startswith("N8N_API_KEY="):
                return line.strip().split("=", 1)[1]
    print("ERROR: N8N_API_KEY not found in .env")
    sys.exit(1)


def api_get(path, api_key):
    req = urllib.request.Request(
        f"{N8N_URL}{path}",
        headers={"X-N8N-API-KEY": api_key, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def get_workflow_name_to_id(api_key):
    resp = api_get("/api/v1/workflows?limit=100", api_key)
    items = resp if isinstance(resp, list) else resp.get("data", [])
    return {w["name"]: w["id"] for w in items}


def resolve_target_name(node_name):
    """Given an Execute Workflow node name, return the target workflow name."""
    if node_name.startswith("Call "):
        return node_name[len("Call "):]   # "Call wf_case_analysis" → "wf_case_analysis"
    return TRIGGER_NODE_MAP.get(node_name)


def fix_file(filepath, name_to_id):
    with open(filepath, encoding='utf-8') as f:
        wf = json.load(f)

    changed = False
    for node in wf.get("nodes", []):
        if node.get("type") != "n8n-nodes-base.executeWorkflow":
            continue

        node_name = node.get("name", "")
        target_wf_name = resolve_target_name(node_name)
        if not target_wf_name:
            print(f"    ⚠️  Cannot resolve target for node '{node_name}' — skipping")
            continue

        new_id = name_to_id.get(target_wf_name)
        if not new_id:
            print(f"    ⚠️  Workflow '{target_wf_name}' not found in n8n — skipping")
            continue

        wf_id_block = node.get("parameters", {}).get("workflowId", {})
        old_id = wf_id_block.get("value", "")
        if old_id != new_id:
            wf_id_block["value"] = new_id
            wf_id_block["mode"] = "id"
            print(f"    ✓ {node_name} → {target_wf_name} (id: {old_id[:8]}... → {new_id})")
            changed = True

    if changed:
        with open(filepath, "w", encoding='utf-8') as f:
            json.dump(wf, f, indent=2, ensure_ascii=False)

    return changed


def main():
    api_key = load_api_key()

    print("Fetching current workflow IDs from n8n ...")
    name_to_id = get_workflow_name_to_id(api_key)
    print(f"  Found {len(name_to_id)} workflows\n")

    files = sorted(glob.glob(os.path.join(WORKFLOWS_DIR, "*.json")))
    total_changed = 0

    for filepath in files:
        with open(filepath, encoding='utf-8') as f:
            wf_name = json.load(f).get("name", filepath)
        print(f"[{wf_name}]")
        changed = fix_file(filepath, name_to_id)
        if not changed:
            print("    → No changes needed")
        else:
            total_changed += 1
        print()

    print(f"{total_changed} file(s) updated.")
    if total_changed > 0:
        print("\nNext: re-import workflows to push the updated IDs to n8n:")
        print("  Git Bash: bash n8n/import.sh")
        print("  PowerShell: python scripts/activate_workflows.py")


if __name__ == "__main__":
    main()
