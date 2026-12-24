"""
setup_n8n.py

Creates every credential the workflows use from the values in .env, then wires
the real credential ids into the workflows that are already imported in n8n.

Run from the repo root, after n8n/import.sh:
  python scripts/setup_n8n.py

  1. Checks that every credential name used in n8n/workflows/*.json is one this
     script knows how to create (so a new workflow cannot silently go without).
  2. Creates the missing credentials through the n8n API.
  3. Writes the real credential ids into the imported workflows.
  4. Optionally gives the demo loan your phone (DEMO_CUSTOMER_PHONE in .env).

n8n Variables are not used: the community edition does not have them. Settings such
as WEBHOOK_URL reach the workflows as container environment variables (docker-compose.yml).

Razorpay and Sarvam have no credential in n8n: the workflows read RAZORPAY_KEY_ID,
RAZORPAY_KEY_SECRET and SARVAM_API_KEY from the container environment.
"""

import glob
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

N8N_URL = os.environ.get("N8N_URL", "http://localhost:5679")
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
WORKFLOWS_DIR = os.path.join(ROOT, "n8n", "workflows")

# One entry per credential name used by any workflow.
CREDENTIALS = [
    {
        "name": "Collections Postgres",
        "type": "postgres",
        "check_keys": ["POSTGRES_USER", "POSTGRES_PASSWORD"],
        "build_data": lambda e: {
            "host": "postgres", "port": 5432, "database": "n8n",
            "user": e["POSTGRES_USER"], "password": e["POSTGRES_PASSWORD"],
            "maxConnections": 100, "allowUnauthorizedCerts": False,
            "ssl": "disable", "sshTunnel": False,
        },
    },
    {
        "name": "Collections Twilio",
        "type": "twilioApi",
        "check_keys": ["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN"],
        "build_data": lambda e: {
            "authType": "authToken",
            "accountSid": e["TWILIO_ACCOUNT_SID"], "authToken": e["TWILIO_AUTH_TOKEN"],
        },
    },
    {
        # Downloads call recordings and WhatsApp media from api.twilio.com
        "name": "Twilio Media Basic Auth",
        "type": "httpBasicAuth",
        "check_keys": ["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN"],
        "build_data": lambda e: {"user": e["TWILIO_ACCOUNT_SID"], "password": e["TWILIO_AUTH_TOKEN"]},
    },
    {
        "name": "Case Analysis API Key",
        "type": "httpHeaderAuth",
        "check_keys": ["CASE_ANALYSIS_API_KEY"],
        "build_data": lambda e: {"name": "x-api-key", "value": e["CASE_ANALYSIS_API_KEY"]},
    },
    {
        "name": "Collections AWS",
        "type": "aws",
        "check_keys": ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"],
        "build_data": lambda e: {
            "region": "ap-south-1",
            "accessKeyId": e["AWS_ACCESS_KEY_ID"], "secretAccessKey": e["AWS_SECRET_ACCESS_KEY"],
            "temporaryCredentials": False, "customEndpoints": False,
        },
    },
]

# Values that mean "not filled in yet"
PLACEHOLDERS = {
    "", "replace_with_sarvam_key", "replace_after_n8n_first_login", "ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
    "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx", "AKIAxxxxxxxxxxxxxxxx", "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
    "rzp_test_xxxxxxxxxxxxxxxx", "change_me_in_dot_env", "replace_with_api_gateway_url", "replace_with_api_key",
}


def load_env():
    env_path = os.path.join(ROOT, ".env")
    if not os.path.exists(env_path):
        print("ERROR: .env file not found. Run from the repo root.")
        sys.exit(1)
    env = {}
    with open(env_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, val = line.partition("=")
                env[key.strip()] = val.strip()
    return env


def is_configured(env, keys):
    return all(env.get(k, "") not in PLACEHOLDERS for k in keys)


def api_request(method, path, body=None, api_key=""):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        f"{N8N_URL}{path}", data=data, method=method,
        headers={"X-N8N-API-KEY": api_key, "Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            return (json.loads(raw) if raw else {}), None
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}: {e.read().decode()[:300]}"
    except urllib.error.URLError as e:
        return None, f"Connection error: {e.reason}"


def paginated_get(path, api_key):
    results, cursor = [], None
    while True:
        sep = "&" if "?" in path else "?"
        url = path + (f"{sep}cursor={cursor}" if cursor else "")
        resp, err = api_request("GET", url, api_key=api_key)
        if err:
            raise RuntimeError(f"GET {url} failed: {err}")
        if isinstance(resp, list):
            return results + resp
        results.extend(resp.get("data", []))
        cursor = resp.get("nextCursor")
        if not cursor:
            return results


# -- Step 1: every credential a workflow uses must be creatable ----------------

def credentials_used_by_workflows():
    used = {}
    for path in sorted(glob.glob(os.path.join(WORKFLOWS_DIR, "*.json"))):
        with open(path, encoding="utf-8") as f:
            wf = json.load(f)
        for node in wf.get("nodes", []):
            for ctype, ref in (node.get("credentials") or {}).items():
                used.setdefault(ref.get("name"), set()).add((ctype, os.path.basename(path)))
    return used


def check_workflow_credentials():
    print("-" * 50)
    print("Step 1: credentials the workflows use")
    print("-" * 50)
    known = {c["name"]: c["type"] for c in CREDENTIALS}
    ok = True
    for name, uses in sorted(credentials_used_by_workflows().items()):
        types = {t for t, _ in uses}
        files = sorted({f for _, f in uses})
        if name not in known:
            print(f"  MISSING  '{name}' ({', '.join(types)}) used by {', '.join(files)} - add it to CREDENTIALS")
            ok = False
        elif known[name] not in types:
            print(f"  TYPE?    '{name}' is {known[name]} here but {', '.join(types)} in {', '.join(files)}")
            ok = False
        else:
            print(f"  ok       {name}")
    print()
    return ok


# -- Step 2: create credentials ------------------------------------------------

def create_credentials(env, api_key):
    print("-" * 50)
    print("Step 2: creating credentials")
    print("-" * 50)
    existing = {c["name"]: c["id"] for c in paginated_get("/api/v1/credentials", api_key)}
    problems = []

    for cred in CREDENTIALS:
        name = cred["name"]
        if name in existing:
            print(f"  ok       {name} (already exists, id={existing[name]})")
            continue
        if not is_configured(env, cred["check_keys"]):
            print(f"  SKIPPED  {name} (fill in {', '.join(cred['check_keys'])} in .env)")
            problems.append(name)
            continue
        payload = {"name": name, "type": cred["type"], "data": cred["build_data"](env)}
        resp, err = api_request("POST", "/api/v1/credentials", body=payload, api_key=api_key)
        if err:
            print(f"  FAILED   {name}: {err}")
            problems.append(name)
        else:
            print(f"  created  {name} (id={(resp or {}).get('id', '?')})")

    if problems:
        print("\n  Not created: " + ", ".join(problems))
        print("  Create them in the n8n UI (Settings > Credentials) with exactly these names, then run this script again.")
    print()
    return not problems


# -- Step 3: wire credential ids into the imported workflows -------------------

def patch_node_credentials(node, cred_map):
    patched = False
    for ref in (node.get("credentials") or {}).values():
        name = ref.get("name")
        if name in cred_map:
            if ref.get("id") != cred_map[name]:
                ref["id"] = cred_map[name]
                patched = True
        else:
            print(f"      no credential named '{name}' in n8n (node '{node.get('name')}')")
    return patched


def wire_credentials(api_key):
    print("-" * 50)
    print("Step 3: wiring credentials into workflows")
    print("-" * 50)
    cred_map = {c["name"]: c["id"] for c in paginated_get("/api/v1/credentials", api_key)}
    if not cred_map:
        print("  No credentials in n8n - nothing to wire.\n")
        return
    updated = 0
    for summary in paginated_get("/api/v1/workflows?limit=250", api_key):
        full, err = api_request("GET", f"/api/v1/workflows/{summary['id']}", api_key=api_key)
        if err:
            print(f"  [{summary['name']}] could not fetch: {err}")
            continue
        changed = [n["name"] for n in full.get("nodes", []) if patch_node_credentials(n, cred_map)]
        if not changed:
            print(f"  [{summary['name']}] already correct")
            continue
        payload = {k: full.get(k) for k in ("name", "nodes", "connections", "settings") if full.get(k) is not None}
        _, err = api_request("PUT", f"/api/v1/workflows/{summary['id']}", body=payload, api_key=api_key)
        if err:
            print(f"  [{summary['name']}] failed to save: {err}")
        else:
            print(f"  [{summary['name']}] patched {len(changed)} node(s)")
            updated += 1
    print(f"\n  {updated} workflow(s) updated.\n")


# -- Step 4: optional demo phone -----------------------------------------------

def seed_demo_phone(env):
    print("-" * 50)
    print("Step 4: demo customer phone")
    print("-" * 50)
    phone = env.get("DEMO_CUSTOMER_PHONE", "")
    if not phone or phone in PLACEHOLDERS or "XXXXXXXXXX" in phone or "REPLACEME" in phone:
        print("  DEMO_CUSTOMER_PHONE not set in .env - skipped\n")
        return
    # The phone goes in as a psql variable, never into the SQL text.
    sql = (
        "UPDATE loan_accounts SET customer_phone = :'phone', customer_whatsapp = :'phone' WHERE loan_id = 'LOAN-PK-2024-001';\n"
        "UPDATE case_state SET customer_phone = :'phone', customer_whatsapp = :'phone' WHERE loan_id = 'LOAN-PK-2024-001';\n"
    )
    result = subprocess.run(
        ["docker", "compose", "exec", "-T", "postgres", "psql", "-U", env.get("POSTGRES_USER", "n8n"), "-d", "n8n",
         "-v", f"phone={phone}"],
        input=sql, capture_output=True, text=True, cwd=ROOT,
    )
    if result.returncode != 0:
        print(f"  FAILED: {result.stderr.strip()[:200]}\n")
    else:
        print("  demo loan LOAN-PK-2024-001 now uses DEMO_CUSTOMER_PHONE\n")


def check_internal_key(env):
    """The webhooks refuse every request while INTERNAL_WEBHOOK_KEY is empty. The old example value is public, so it is refused here too."""
    key = env.get("INTERNAL_WEBHOOK_KEY", "")
    if key in ("", "replace_with_random_secret"):
        print("ERROR: INTERNAL_WEBHOOK_KEY is empty (or still the old example value) in .env")
        print("  It is the shared secret between the dashboard backend and the n8n webhooks. Set it, then restart n8n and the backend:")
        print('  python3 -c "import secrets; print(secrets.token_hex(24))"')
        sys.exit(1)


def main():
    env = load_env()
    check_internal_key(env)
    api_key = env.get("N8N_API_KEY", "")
    if api_key in PLACEHOLDERS:
        print("ERROR: N8N_API_KEY not set in .env")
        print("  Open n8n > Settings > n8n API > Create API key, then put it in .env")
        sys.exit(1)

    print(f"n8n: {N8N_URL}\n")
    all_known = check_workflow_credentials()
    created_all = create_credentials(env, api_key)
    wire_credentials(api_key)
    seed_demo_phone(env)

    print("-" * 50)
    if all_known and created_all:
        print("Done. Next: python scripts/activate_workflows.py")
    else:
        print("Done, with the problems listed above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
