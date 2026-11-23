"""
update_ngrok_url.py

Updates the n8n WEBHOOK_URL variable when the ngrok URL changes on restart.
Prints the manual steps needed for Twilio and Razorpay.

Run from repo root:
  PowerShell: python scripts/update_ngrok_url.py https://<new-ngrok-url>
"""

import json
import os
import subprocess
import sys
import urllib.request
import urllib.error

N8N_URL = "http://localhost:5679"
VARIABLE_NAME = "WEBHOOK_URL"


def load_env(path=".env"):
    env = {}
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, _, v = line.partition("=")
                    env[k.strip()] = v.strip()
    except FileNotFoundError:
        pass
    return env


def n8n_request(method, path, body=None, api_key=""):
    url = f"{N8N_URL}{path}"
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Content-Type": "application/json",
            "X-N8N-API-KEY": api_key,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, {}


def update_via_api(new_url, api_key):
    status, data = n8n_request("GET", "/api/v1/variables?limit=100", api_key=api_key)
    if status == 403:
        return False, "API returned 403 (community edition)"
    if status != 200:
        return False, f"GET variables returned HTTP {status}"

    items = data.get("data", [])
    var = next((v for v in items if v.get("key") == VARIABLE_NAME), None)
    if not var:
        return False, f"Variable '{VARIABLE_NAME}' not found in n8n"

    var_id = var["id"]
    status, _ = n8n_request(
        "PATCH",
        f"/api/v1/variables/{var_id}",
        body={"key": VARIABLE_NAME, "value": new_url},
        api_key=api_key,
    )
    if status in (200, 204):
        return True, None
    return False, f"PATCH returned HTTP {status}"


def update_via_postgres(new_url, env):
    user = env.get("POSTGRES_USER", "n8n")
    # Use parameterised-style substitution via psql's -v flag so that new_url
    # and user are never interpolated into a shell string — subprocess.run with
    # a list avoids shell injection entirely.
    sql = f"UPDATE variables SET value = :'new_url' WHERE key = '{VARIABLE_NAME}';"
    result = subprocess.run(
        [
            "docker", "compose", "exec", "-T", "postgres",
            "psql", "-U", user, "-d", "n8n",
            "-v", f"new_url={new_url}",
            "-c", sql,
        ],
        capture_output=True,
    )
    return result.returncode == 0


def main():
    if len(sys.argv) != 2 or not sys.argv[1].startswith("https://"):
        print("Usage: python scripts/update_ngrok_url.py https://<new-ngrok-url>")
        print("Example: python scripts/update_ngrok_url.py https://abc123.ngrok.io")
        sys.exit(1)

    new_url = sys.argv[1].rstrip("/")
    env = load_env()
    api_key = env.get("N8N_API_KEY", "")

    print(f"\nUpdating WEBHOOK_URL to: {new_url}\n")

    ok, err = update_via_api(new_url, api_key)
    if ok:
        print("✓ n8n WEBHOOK_URL updated via API")
    else:
        print(f"  API method failed ({err}), trying Postgres fallback...")
        if update_via_postgres(new_url, env):
            print("✓ n8n WEBHOOK_URL updated via Postgres")
        else:
            print("✗ Failed to update n8n WEBHOOK_URL — update manually in n8n UI → Settings → Variables")

    print(f"""
Manual steps required:

📱 Twilio — update sandbox inbound URL:
   Go to: https://console.twilio.com → Messaging → Try it out → Send a WhatsApp message
   Set "When a message comes in" to:
   {new_url}/webhook/whatsapp-inbound

💳 Razorpay — update webhook URL:
   Go to: https://dashboard.razorpay.com → Settings → Webhooks
   Update URL to:
   {new_url}/webhook/razorpay-payment
   (event: payment_link.paid)
""")


if __name__ == "__main__":
    main()
