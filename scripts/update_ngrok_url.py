"""
update_ngrok_url.py

Sets WEBHOOK_URL in .env to the new public (ngrok) URL, then tells you which
containers to recreate. Works on the community edition: it does not use n8n
Variables, which community n8n does not support.

Run from the repo root:
  python scripts/update_ngrok_url.py https://<new-ngrok-url>
"""

import os
import re
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ENV_PATH = os.path.join(ROOT, ".env")
KEY = "WEBHOOK_URL"
# Containers (compose services) that read WEBHOOK_URL
SERVICES = ["n8n", "backend"]


def set_env_value(path, key, value):
    """Replace `key=...` in the file, or append it. Every other line is left untouched."""
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(newline)
    pattern = re.compile(rf"^\s*{re.escape(key)}\s*=")
    found = False
    for i, line in enumerate(lines):
        if pattern.match(line):
            lines[i] = f"{key}={value}"
            found = True
            break
    if not found:
        if lines and lines[-1] == "":
            lines.insert(len(lines) - 1, f"{key}={value}")
        else:
            lines.append(f"{key}={value}")
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(newline.join(lines))
    return found


def main():
    if len(sys.argv) != 2 or not sys.argv[1].startswith("https://"):
        print("Usage: python scripts/update_ngrok_url.py https://<new-ngrok-url>")
        print("Example: python scripts/update_ngrok_url.py https://abc123.ngrok-free.app")
        sys.exit(1)

    new_url = sys.argv[1].strip().rstrip("/")
    if not os.path.exists(ENV_PATH):
        print("ERROR: .env not found. Copy .env.example to .env first.")
        sys.exit(1)

    existed = set_env_value(ENV_PATH, KEY, new_url)
    print(f"{KEY} {'updated' if existed else 'added'} in .env: {new_url}\n")

    print(f"""Now recreate the containers that read it (a plain restart does not reload .env):

  docker compose up -d {' '.join(SERVICES)}

Then update the two outside services by hand:

  Twilio - sandbox inbound URL (Messaging > Try it out > Send a WhatsApp message):
    {new_url}/webhook/whatsapp-inbound

  Razorpay - webhook (Settings > Webhooks, event payment_link.paid):
    {new_url}/webhook/razorpay-payment

Twilio voice callback URLs are set per call from WEBHOOK_URL, so they need no manual step.
""")


if __name__ == "__main__":
    main()
