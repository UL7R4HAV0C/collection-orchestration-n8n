"""
fix_workflow_ids.py

Points every Execute Workflow node in n8n/workflows/*.json at the workflow's
current id in n8n, and sets each file's own top-level id to the same id, so that
the file ids and the links between files stay in step. Ids change on every fresh
import, so run this after one (n8n/import.sh does it for you).

How a node finds its target, in this order:
  1. a workflow name or short alias inside the node name
     ("Call wf_case_analysis", "Trigger Tele Rehab", "Escalate to Field Recommend" ...)
  2. a known old id (the ids that shipped in the repo before this script existed)
Every sub-workflow link must resolve. If one does not, the script lists it and exits with 2.

Exit codes: 0 nothing to change, 10 files were changed (re-import them), 2 a link could not be resolved.

Run from the repo root:  python scripts/fix_workflow_ids.py
"""

import glob
import json
import os
import re
import sys
import urllib.error
import urllib.request

N8N_URL = os.environ.get("N8N_URL", "http://localhost:5679")
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
WORKFLOWS_DIR = os.path.join(ROOT, "n8n", "workflows")

# Words that identify a workflow inside a node name. Longest match wins.
ALIASES = {
    "pre due sms": "wf_pre_due_sms",
    "pre due voice": "wf_pre_due_voice",
    "bounce detection": "wf_bounce_detection",
    "voice bot bounce": "wf_voice_bot_bounce",
    "voice bot": "wf_voice_bot_bounce",
    "ocr screenshot": "wf_ocr_screenshot",
    "field recommend": "wf_field_recommend",
    "field collection": "wf_field_collection",
    "case analysis": "wf_case_analysis",
    "tele rehab": "wf_tele_rehab",
    "next cycle monitor": "wf_next_cycle_monitor",
    "next cycle": "wf_next_cycle_monitor",
    "orchestrator": "Orchestrator \u2014 Collections",
}

# Ids that were hard-coded before ids were resolved by name (fallback for renamed nodes).
LEGACY_IDS = {
    "cxjCpSkzhj295kOx": "wf_voice_bot_bounce",
    "TvrXkpN5VVGlAOwX": "wf_ocr_screenshot",
    "Z7p9sDC7gE7QdfZH": "wf_field_recommend",
    "WSV7VFPXBoCq1xOG": "wf_field_collection",
    "7Bgw5IOLXcEzPlqm": "wf_case_analysis",
    "xJf05VTfVZGqEw52": "wf_tele_rehab",
    "QDUqOkYiXaQ8FWAB": "wf_next_cycle_monitor",
}


def load_api_key():
    key = os.environ.get("N8N_API_KEY", "")
    if not key:
        env_path = os.path.join(ROOT, ".env")
        try:
            with open(env_path, encoding="utf-8") as f:
                for line in f:
                    if line.startswith("N8N_API_KEY="):
                        key = line.strip().split("=", 1)[1]
        except FileNotFoundError:
            pass
    if not key or key == "replace_after_n8n_first_login":
        print("ERROR: N8N_API_KEY not set (.env or environment)")
        sys.exit(1)
    return key


def api_get(path, api_key):
    req = urllib.request.Request(
        f"{N8N_URL}{path}",
        headers={"X-N8N-API-KEY": api_key, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read())


def get_workflow_name_to_id(api_key):
    result, cursor = {}, None
    while True:
        resp = api_get("/api/v1/workflows?limit=100" + (f"&cursor={cursor}" if cursor else ""), api_key)
        items = resp if isinstance(resp, list) else resp.get("data", [])
        result.update({w["name"]: w["id"] for w in items})
        cursor = None if isinstance(resp, list) else resp.get("nextCursor")
        if not cursor:
            return result


def normalise(text):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", text.lower().replace("wf_", ""))).strip()


def resolve_target_name(node_name, old_id):
    norm = normalise(node_name)
    for alias in sorted(ALIASES, key=len, reverse=True):
        if alias in norm:
            return ALIASES[alias]
    return LEGACY_IDS.get(old_id)


def fix_file(filepath, name_to_id, unresolved):
    with open(filepath, encoding="utf-8") as f:
        wf = json.load(f)

    changed = False
    own_id = name_to_id.get(wf.get("name"))
    if not own_id:
        unresolved.append(f"{os.path.basename(filepath)}: workflow '{wf.get('name')}' is not in n8n")
    elif wf.get("id") != own_id:
        print(f"    (own id) {wf.get('id')} -> {own_id}")
        wf["id"] = own_id
        changed = True
    for node in wf.get("nodes", []):
        if node.get("type") != "n8n-nodes-base.executeWorkflow":
            continue
        node_name = node.get("name", "")
        block = node.get("parameters", {}).get("workflowId")
        if isinstance(block, str):
            block = {"__rl": True, "value": block, "mode": "id"}
            node["parameters"]["workflowId"] = block
        if not isinstance(block, dict):
            unresolved.append(f"{os.path.basename(filepath)}: '{node_name}' has no workflowId")
            continue
        old_id = block.get("value", "")

        target = resolve_target_name(node_name, old_id)
        if not target:
            unresolved.append(f"{os.path.basename(filepath)}: cannot tell which workflow '{node_name}' calls")
            continue
        new_id = name_to_id.get(target)
        if not new_id:
            unresolved.append(f"{os.path.basename(filepath)}: '{node_name}' calls '{target}', which is not in n8n")
            continue

        if old_id != new_id:
            block["value"] = new_id
            block["mode"] = "id"
            print(f"    {node_name} -> {target} ({old_id} -> {new_id})")
            changed = True

    if changed:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(wf, f, indent=2, ensure_ascii=False)
            f.write("\n")
    return changed


def main():
    api_key = load_api_key()
    print("Fetching current workflow ids from n8n ...")
    try:
        name_to_id = get_workflow_name_to_id(api_key)
    except (urllib.error.URLError, OSError) as e:
        print(f"ERROR: cannot reach n8n at {N8N_URL}: {e}")
        sys.exit(1)
    print(f"  Found {len(name_to_id)} workflows\n")

    unresolved, total_changed = [], 0
    for filepath in sorted(glob.glob(os.path.join(WORKFLOWS_DIR, "*.json"))):
        with open(filepath, encoding="utf-8") as f:
            wf_name = json.load(f).get("name", filepath)
        print(f"[{wf_name}]")
        if fix_file(filepath, name_to_id, unresolved):
            total_changed += 1
        else:
            print("    no changes needed")

    print(f"\n{total_changed} file(s) updated.")
    if unresolved:
        print("\nCould not resolve these links:")
        for u in unresolved:
            print("  -", u)
        sys.exit(2)
    if total_changed:
        print("Re-import to push the new ids:  bash n8n/import.sh")
        sys.exit(10)


if __name__ == "__main__":
    main()
