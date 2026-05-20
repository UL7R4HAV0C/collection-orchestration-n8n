"""
setup_n8n.py

One-shot n8n setup: creates all credentials from .env values, then wires
them to every workflow node that references them.

Run from repo root:
  PowerShell: python scripts/setup_n8n.py

What it does:
  1. Reads credential values from .env
  2. Creates any missing credentials in n8n via POST /api/v1/credentials
  3. Skips credentials whose .env values are still placeholders
  4. Wires real credential IDs to all workflow nodes (same as assign_credentials.py)
"""

import json
import os
import sys
import urllib.request
import urllib.error

N8N_URL = "http://localhost:5679"

# ── Credential definitions ────────────────────────────────────────────────────
# Each entry: (display_name, n8n_type, build_data_fn, placeholder_check_keys)
#
# build_data_fn receives the parsed .env dict and returns the credential
# data dict (the "data" field in the POST body).
# placeholder_check_keys: list of .env keys that must be non-placeholder
# for the credential to be created.

CREDENTIALS = [
    {
        "name": "Collections Postgres",
        "type": "postgres",
        "check_keys": ["POSTGRES_USER", "POSTGRES_PASSWORD"],
        "build_data": lambda e: {
            "host": "postgres",
            "port": 5432,
            "database": "n8n",
            "user": e["POSTGRES_USER"],
            "password": e["POSTGRES_PASSWORD"],
            "ssl": False,
        },
    },
    {
        "name": "Collections Twilio",
        "type": "twilioApi",
        "check_keys": ["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN"],
        "build_data": lambda e: {
            "accountSid": e["TWILIO_ACCOUNT_SID"],
            "authToken": e["TWILIO_AUTH_TOKEN"],
        },
    },
    {
        "name": "Voice Bot API (Sarvam AI)",
        "type": "httpHeaderAuth",
        "check_keys": ["SARVAM_API_KEY"],
        "build_data": lambda e: {
            "name": "api-subscription-key",
            "value": e["SARVAM_API_KEY"],
        },
    },
    {
        "name": "Case Analysis API Key",
        "type": "httpHeaderAuth",
        "check_keys": ["CASE_ANALYSIS_API_KEY"],
        "build_data": lambda e: {
            "name": "x-api-key",
            "value": e["CASE_ANALYSIS_API_KEY"],
        },
    },
    {
        "name": "Collections AWS",
        "type": "aws",
        "check_keys": ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"],
        "build_data": lambda e: {
            "accessKeyId": e["AWS_ACCESS_KEY_ID"],
            "secretAccessKey": e["AWS_SECRET_ACCESS_KEY"],
            "region": "ap-south-1",
        },
    },
    {
        "name": "Collections Razorpay",
        "type": "httpBasicAuth",
        "check_keys": ["RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET"],
        "build_data": lambda e: {
            "user": e["RAZORPAY_KEY_ID"],
            "password": e["RAZORPAY_KEY_SECRET"],
        },
    },
]

# Values that mean "not configured yet" — skip credential creation if found
PLACEHOLDERS = {
    "replace_with_sarvam_key",
    "replace_after_n8n_first_login",
    "ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
    "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
    "AKIAxxxxxxxxxxxxxxxx",
    "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
    "rzp_test_xxxxxxxxxxxxxxxx",
    "change_me_in_dot_env",
    "replace_with_api_gateway_url",
    "replace_with_api_key",
    "",
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def load_env():
    env_path = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".env"))
    if not os.path.exists(env_path):
        print("ERROR: .env file not found. Run from repo root.")
        sys.exit(1)
    env = {}
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, _, val = line.partition("=")
                env[key.strip()] = val.strip()
    return env


def is_configured(env, keys):
    for k in keys:
        val = env.get(k, "")
        if not val or val in PLACEHOLDERS:
            return False
    return True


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
    results = []
    cursor = None
    while True:
        url = path + (f"?cursor={cursor}" if cursor else "")
        resp, err = api_request("GET", url, api_key=api_key)
        if err:
            raise RuntimeError(f"GET {url} failed: {err}")
        if isinstance(resp, list):
            results.extend(resp)
            break
        elif isinstance(resp, dict):
            results.extend(resp.get("data", []))
            cursor = resp.get("nextCursor")
            if not cursor:
                break
    return results


# ── Step 1: Create n8n Variables (used by Code nodes, e.g. SigV4 signing) ─────

N8N_VARIABLES = [
    {"key": "AWS_ACCESS_KEY_ID",     "env_key": "AWS_ACCESS_KEY_ID"},
    {"key": "AWS_SECRET_ACCESS_KEY", "env_key": "AWS_SECRET_ACCESS_KEY"},
    {"key": "WEBHOOK_URL",           "env_key": "WEBHOOK_URL"},
    {"key": "CASE_ANALYSIS_API_URL", "env_key": "CASE_ANALYSIS_API_URL"},
]


def _set_variables_via_db(env):
    """Fallback: write variables directly to n8n's PostgreSQL when the API is blocked."""
    import subprocess
    for var in N8N_VARIABLES:
        key = var["key"]
        val = env.get(var["env_key"], "")
        if not val or val in PLACEHOLDERS:
            print(f"  ⚠️  {key} — skipped (not set in .env)")
            continue
        sql = (
            f"INSERT INTO variables (id, key, type, value) "
            f"VALUES (gen_random_uuid(), '{key}', 'string', '{val}') "
            f"ON CONFLICT (key) WHERE \"projectId\" IS NULL DO UPDATE SET value = EXCLUDED.value;"
        )
        result = subprocess.run(
            ["docker", "compose", "exec", "postgres", "psql", "-U", "n8n", "-d", "n8n", "-c", sql],
            capture_output=True, text=True
        )
        if result.returncode != 0:
            print(f"  ✗  {key} — DB insert failed: {result.stderr.strip()[:80]}")
        else:
            print(f"  ✓  {key} — set via DB")


def create_n8n_variables(env, api_key):
    print("─" * 50)
    print("Step 1: Creating n8n Variables")
    print("─" * 50)

    existing_raw, err = api_request("GET", "/api/v1/variables", api_key=api_key)
    if err:
        print(f"  ⚠️  Public API blocked ({err})")
        print(f"  → Falling back to direct DB insert via docker compose exec ...")
        _set_variables_via_db(env)
        print()
        return

    existing_keys = set()
    items = existing_raw if isinstance(existing_raw, list) else existing_raw.get("data", [])
    for v in items:
        existing_keys.add(v.get("key", ""))

    created = skipped = 0
    for var in N8N_VARIABLES:
        key = var["key"]
        val = env.get(var["env_key"], "")
        if not val or val in PLACEHOLDERS:
            print(f"  ⚠️  {key} — skipped (not set in .env)")
            skipped += 1
            continue
        if key in existing_keys:
            print(f"  ✓  {key} — already exists")
            skipped += 1
            continue
        _, err = api_request("POST", "/api/v1/variables", body={"key": key, "value": val}, api_key=api_key)
        if err:
            print(f"  ✗  {key} — failed: {err}")
        else:
            print(f"  ✓  {key} — created")
            created += 1

    print(f"\n  {created} created, {skipped} skipped\n")


# ── Step 2: Create credentials ────────────────────────────────────────────────

def create_credentials(env, api_key):
    print("─" * 50)
    print("Step 2: Creating credentials")
    print("─" * 50)

    existing_raw = paginated_get("/api/v1/credentials", api_key)
    existing = {c["name"]: c["id"] for c in existing_raw}

    created = 0
    skipped_placeholder = 0
    skipped_exists = 0

    for cred in CREDENTIALS:
        name = cred["name"]

        if not is_configured(env, cred["check_keys"]):
            print(f"  ⚠️  {name} — skipped (placeholder values in .env)")
            skipped_placeholder += 1
            continue

        if name in existing:
            print(f"  ✓  {name} — already exists (id={existing[name]})")
            skipped_exists += 1
            continue

        data = cred["build_data"](env)
        payload = {
            "name": name,
            "type": cred["type"],
            "data": data,
            "nodesAccess": [],
        }

        resp, err = api_request("POST", "/api/v1/credentials", body=payload, api_key=api_key)

        if err:
            # Fall back to /rest/credentials if public API rejects it
            resp, err2 = api_request("POST", "/rest/credentials", body=payload, api_key=api_key)
            if err2:
                print(f"  ✗  {name} — failed: {err} | fallback: {err2}")
                continue

        cred_id = (resp or {}).get("id") or ((resp or {}).get("data", {}) or {}).get("id", "?")
        print(f"  ✓  {name} — created (id={cred_id})")
        created += 1

    print(f"\n  {created} created, {skipped_exists} already existed, {skipped_placeholder} skipped (no .env value)\n")


# ── Step 2: Wire credentials to workflow nodes ────────────────────────────────

def build_cred_map(api_key):
    creds = paginated_get("/api/v1/credentials", api_key)
    return {c["name"]: {"id": c["id"], "name": c["name"]} for c in creds}


def patch_node_credentials(node, cred_map):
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
            print(f"      ⚠️  Credential '{name}' not in n8n — skipping node")
    return patched


def wire_credentials(api_key):
    print("─" * 50)
    print("Step 3: Wiring credentials to workflow nodes")
    print("─" * 50)

    cred_map = build_cred_map(api_key)
    if not cred_map:
        print("  No credentials found — nothing to wire.")
        return

    print(f"  Credentials available: {', '.join(sorted(cred_map))}\n")

    summaries = paginated_get("/api/v1/workflows", api_key)
    updated = skipped = 0

    for summary in summaries:
        wf_id = summary["id"]
        wf_name = summary["name"]
        print(f"  [{wf_name}]")

        full_wf, err = api_request("GET", f"/api/v1/workflows/{wf_id}", api_key=api_key)
        if err:
            print(f"    ✗ Could not fetch: {err}\n")
            continue

        nodes = full_wf.get("nodes", [])
        changed = False
        for node in nodes:
            if patch_node_credentials(node, cred_map):
                print(f"    ✓ Patched: {node.get('name', '?')}")
                changed = True

        if not changed:
            print("    → No changes needed.")
            skipped += 1
            print()
            continue

        payload = {
            "name": full_wf["name"],
            "nodes": full_wf["nodes"],
            "connections": full_wf.get("connections", {}),
            "settings": full_wf.get("settings", {}),
        }
        _, err = api_request("PUT", f"/api/v1/workflows/{wf_id}", body=payload, api_key=api_key)
        if err:
            print(f"    ✗ Failed to save: {err}")
        else:
            print(f"    → Saved.")
            updated += 1
        print()

    print(f"  {updated} workflows updated, {skipped} already correct.")


# ── Step 4: Sync demo customer phone from .env ────────────────────────────────

def seed_demo_phone(env):
    print("─" * 50)
    print("Step 4: Syncing demo customer phone")
    print("─" * 50)

    phone = env.get("DEMO_CUSTOMER_PHONE", "")
    if not phone or phone in PLACEHOLDERS or "XXXXXXXXXX" in phone or "REPLACEME" in phone:
        print("  ⚠️  DEMO_CUSTOMER_PHONE not set in .env — skipping")
        print()
        return

    import subprocess
    sql = (
        f"UPDATE loan_accounts SET customer_phone='{phone}', customer_whatsapp='{phone}' "
        f"WHERE loan_id='LOAN-PK-2024-001';"
        f"UPDATE case_state SET customer_phone='{phone}', customer_whatsapp='{phone}' "
        f"WHERE loan_id='LOAN-PK-2024-001';"
    )
    result = subprocess.run(
        ["docker", "compose", "exec", "postgres", "psql", "-U", "n8n", "-d", "n8n", "-c", sql],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"  ✗  DB update failed: {result.stderr.strip()}")
    else:
        print(f"  ✓  customer_phone set to {phone} in loan_accounts + case_state")
    print()


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    env = load_env()

    api_key = env.get("N8N_API_KEY", "")
    if not api_key or api_key in PLACEHOLDERS:
        print("ERROR: N8N_API_KEY not set in .env")
        print("  → Go to n8n UI → Settings → API → Create API key, then add it to .env")
        sys.exit(1)

    print(f"n8n: {N8N_URL}\n")

    create_n8n_variables(env, api_key)
    create_credentials(env, api_key)
    wire_credentials(api_key)
    seed_demo_phone(env)

    print("\n" + "─" * 50)
    print("Done.")


if __name__ == "__main__":
    main()
