#!/usr/bin/env python3
"""Writes everything the isolated stack needs into tests/e2e/build/ (git-ignored).

  build/vars.env       values for docker compose and for the tests (all fake, random per run)
  build/n8n.env        the n8n container environment: the real docker-compose.yml n8n environment,
                       resolved with the fake values, plus what an isolated instance needs
  build/certs/         test certificate for the provider host names
  build/seed/          workflows (copied) and credentials for `n8n import:*`
  build/parity.json    what the real docker-compose.yml does not pass to n8n

Nothing here reads the repository .env and nothing secret is printed.
"""
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BUILD = os.path.join(HERE, "build")
N8N_IMAGE = "n8nio/n8n:2.20.6"

PROVIDER_HOSTS = [
    "api.twilio.com", "api.razorpay.com", "api.sarvam.ai", "ai-gateway.e2e.test",
    "s3.ap-south-1.amazonaws.com", "e2e-bucket.s3.ap-south-1.amazonaws.com",
    "s3.amazonaws.com", "e2e-bucket.s3.amazonaws.com",
    "rekognition.ap-south-1.amazonaws.com",
]

# Variables the spec says the workflows read from the environment of n8n.
SPEC_ENV = [
    "INTERNAL_WEBHOOK_KEY", "TWILIO_AUTH_TOKEN", "TWILIO_ACCOUNT_SID", "TWILIO_PHONE_NUMBER",
    "TWILIO_WHATSAPP_NUMBER", "SUPERVISOR_PHONE", "TELE_CALLER_PHONE", "DASHBOARD_URL", "WEBHOOK_URL",
    "CASE_ANALYSIS_API_URL", "PAYMENT_WAIT_SECONDS", "CALL_RETRY_MINUTES", "CALLING_HOURS",
    "RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET", "SARVAM_API_KEY",
]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


def make_vars():
    token = lambda n=16: secrets.token_hex(n)  # noqa: E731
    v = {
        "POSTGRES_USER": "e2e",
        "POSTGRES_PASSWORD": token(),
        "N8N_ENCRYPTION_KEY": token(),
        "WEBHOOK_URL": "http://n8n:5678",
        "N8N_API_KEY": "e2e-not-used",
        "INTERNAL_WEBHOOK_KEY": token(),
        "TWILIO_ACCOUNT_SID": "AC" + "e2e0" * 8,
        "TWILIO_AUTH_TOKEN": token(),
        "TWILIO_PHONE_NUMBER": "+910000000001",
        "TWILIO_WHATSAPP_NUMBER": "+910000000002",
        "SUPERVISOR_PHONE": "+910000000091",
        "TELE_CALLER_PHONE": "+910000000092",
        # E2E_FIELD_AGENT_PHONE= (set but empty) starts the stack without it: run.sh does that for the second pass
        "FIELD_AGENT_PHONE": os.environ.get("E2E_FIELD_AGENT_PHONE", "+910000000093"),
        "DEMO_CUSTOMER_PHONE": "+910000000099",
        "DASHBOARD_URL": "http://dashboard.e2e.test",
        "SARVAM_API_KEY": token(),
        "RAZORPAY_KEY_ID": "rzp_test_e2e" + token(4),
        "RAZORPAY_KEY_SECRET": token(),
        "S3_BUCKET": "e2e-bucket",
        "REGION": "ap-south-1",
        "AWS_ACCESS_KEY_ID": "AKIAE2E" + token(6).upper(),
        "AWS_SECRET_ACCESS_KEY": token(),
        "AWS_ACCOUNT_ID": "000000000000",
        "CASE_ANALYSIS_API_URL": "https://ai-gateway.e2e.test/analyze",
        "CASE_ANALYSIS_API_KEY": token(),
        "CASE_ANALYSIS_PROMPT_ARN": "arn:aws:bedrock:ap-south-1:000000000000:prompt/E2E1",
        "VOICE_ANALYSIS_PROMPT_ARN": "arn:aws:bedrock:ap-south-1:000000000000:prompt/E2E2",
        "OCR_ANALYSIS_PROMPT_ARN": "arn:aws:bedrock:ap-south-1:000000000000:prompt/E2E3",
        # short waits for the tests
        "PAYMENT_WAIT_SECONDS": os.environ.get("E2E_PAYMENT_WAIT_SECONDS", "8"),
        "CALL_RETRY_MINUTES": os.environ.get("E2E_CALL_RETRY_MINUTES", "0.1"),
        "CALLING_HOURS": "0-24",  # the suite runs at any time of day; test_13 checks the real hours
        # localhost high ports for the tests
        "E2E_N8N_PORT": str(free_port()),
        "E2E_FAKE_PORT": str(free_port()),
    }
    return v


def write_env(path, d):
    with open(path, "w") as f:
        for k, val in d.items():
            f.write("%s=%s\n" % (k, val))


def make_certs(path):
    os.makedirs(path, exist_ok=True)
    san = ",".join("DNS:" + h for h in PROVIDER_HOSTS)
    run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "3",
         "-keyout", os.path.join(path, "key.pem"), "-out", os.path.join(path, "cert.pem"),
         "-subj", "/CN=e2e-fake-providers", "-addext", "subjectAltName=" + san,
         "-addext", "basicConstraints=critical,CA:TRUE", "-addext", "keyUsage=digitalSignature,keyCertSign,keyEncipherment"])
    os.chmod(os.path.join(path, "key.pem"), 0o644)  # the fake runs as root; n8n never sees the key


def main_compose_env(vars_path):
    """The n8n environment of the real docker-compose.yml, with the fake values filled in."""
    cmd = ["env", "-i", "PATH=" + os.environ.get("PATH", ""), "HOME=" + os.environ.get("HOME", "/root"),
           "docker", "compose", "--env-file", vars_path, "-f", os.path.join(REPO, "docker-compose.yml"),
           "config", "--format", "json"]
    for k in ("DOCKER_HOST", "DOCKER_CONFIG", "DOCKER_CONTEXT"):
        if os.environ.get(k):
            cmd.insert(3, "%s=%s" % (k, os.environ[k]))
    try:
        out = run(cmd).stdout
        env = json.loads(out)["services"]["n8n"].get("environment") or {}
        return {k: ("" if val is None else str(val)) for k, val in env.items()}, None
    except Exception as e:  # noqa: BLE001
        return {}, "could not read the n8n environment of docker-compose.yml: %s" % getattr(e, "stderr", e)


def remap_references(dest, wfs):
    """Execute Workflow nodes that point at an id nobody has (a file without an id used to get a random one in
    the live n8n) are pointed at the workflow whose name appears in the node name. Only a fallback so that the
    stack still runs; reported in parity.json. Returns the list of remapped nodes."""
    known = {w["id"]: w["name"] for _, w in wfs}
    by_short = {re.sub(r"^wf_", "", w["name"].lower()): w["id"] for _, w in wfs if w["name"].lower().startswith("wf_")}
    remapped = []
    for name, wf in wfs:
        changed = False
        for node in wf.get("nodes", []):
            if node.get("type") != "n8n-nodes-base.executeWorkflow":
                continue
            ref = node["parameters"].get("workflowId")
            value = ref.get("value") if isinstance(ref, dict) else ref
            if not value or value in known:
                continue
            flat = re.sub(r"[^a-z0-9]+", "_", node.get("name", "").lower())
            hits = [i for short, i in by_short.items() if short in flat]
            if len(hits) == 1:
                if isinstance(ref, dict):
                    ref["value"] = hits[0]
                else:
                    node["parameters"]["workflowId"] = hits[0]
                remapped.append("%s: %s -> %s" % (name, node.get("name"), known[hits[0]]))
                changed = True
            else:
                remapped.append("%s: %s -> UNRESOLVED id %s" % (name, node.get("name"), value))
        if changed:
            with open(os.path.join(dest, name), "w") as out:
                json.dump(wf, out)
    return remapped


def load_workflows(dest):
    os.makedirs(dest, exist_ok=True)
    src = os.path.join(REPO, "n8n", "workflows")
    wfs = []
    for name in sorted(os.listdir(src)):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(src, name)) as f:
            data = json.load(f)  # fails loudly if a file does not parse
        changed = False
        if not data.get("id"):
            # n8n 2.20.6 refuses to import a workflow without an id. Give the COPY a stable one so the
            # stack still starts; the source file should carry its own id (reported in parity.json).
            data["id"] = "e2e" + hashlib.md5(name.encode()).hexdigest()[:13]
            data["_e2e_assigned_id"] = True
            changed = True
        for node in data.get("nodes", []):
            if node.get("type") == "n8n-nodes-base.webhook" and not node.get("webhookId"):
                # without a webhookId the CLI import registers /webhook/<workflow id>/<node name>/<path>
                node["webhookId"] = str(uuid.uuid5(uuid.NAMESPACE_URL, "e2e/%s/%s" % (name, node.get("name"))))
                data.setdefault("_e2e_webhook_ids", []).append(node.get("name"))
                changed = True
        if changed:
            with open(os.path.join(dest, name), "w") as out:
                json.dump(data, out)
        else:
            shutil.copy(os.path.join(src, name), os.path.join(dest, name))
        wfs.append((name, data))
    return wfs


CRED_DATA = {
    "postgres": lambda v: {"host": "postgres", "port": 5432, "database": "n8n", "user": v["POSTGRES_USER"],
                           "password": v["POSTGRES_PASSWORD"], "ssl": "disable", "maxConnections": 10},
    "twilioApi": lambda v: {"authType": "authToken", "accountSid": v["TWILIO_ACCOUNT_SID"],
                            "authToken": v["TWILIO_AUTH_TOKEN"]},
    "aws": lambda v: {"region": v["REGION"], "accessKeyId": v["AWS_ACCESS_KEY_ID"],
                      "secretAccessKey": v["AWS_SECRET_ACCESS_KEY"]},
    "httpBasicAuth": lambda v: {"user": "e2e", "password": "e2e"},
    "httpHeaderAuth": lambda v: {"name": "x-api-key", "value": v["CASE_ANALYSIS_API_KEY"]},
}


def credentials(wfs, v):
    seen, out, warn = {}, [], []
    for name, wf in wfs:
        for node in wf.get("nodes", []):
            for ctype, ref in (node.get("credentials") or {}).items():
                cid = str(ref.get("id") or "")
                if not cid:
                    warn.append("%s: node %r uses %s without a credential id" % (name, node.get("name"), ctype))
                    continue
                if cid in seen:
                    if seen[cid] != ctype:
                        warn.append("credential id %s is used for two types (%s, %s)" % (cid, seen[cid], ctype))
                    continue
                seen[cid] = ctype
                mk = CRED_DATA.get(ctype)
                if not mk:
                    warn.append("no fake data for credential type %s (id %s): imported empty" % (ctype, cid))
                out.append({"id": cid, "name": ref.get("name") or ("e2e " + ctype), "type": ctype,
                            "data": mk(v) if mk else {}})
    return out, warn


def env_names_used(wfs):
    names = set()
    for _, wf in wfs:
        text = json.dumps(wf)
        names.update(re.findall(r"\$env\.([A-Z][A-Z0-9_]*)", text))
        names.update(re.findall(r"\$env\[\\?[\"']([A-Z][A-Z0-9_]*)\\?[\"']\]", text))
        names.update(re.findall(r"process\.env\.([A-Z][A-Z0-9_]*)", text))
    return names


def owner_hash(password):
    js = "console.log(require('/usr/local/lib/node_modules/n8n/node_modules/bcryptjs').hashSync(process.argv[1],10))"
    return run(["docker", "run", "--rm", "--network", "none", "--entrypoint", "node", N8N_IMAGE,
                "-e", js, password]).stdout.strip()


def main():
    if os.path.isdir(BUILD):
        for entry in os.listdir(BUILD):
            if entry == "logs":      # failure logs of an earlier pass of the same run (run.sh clears them at its start)
                continue
            path = os.path.join(BUILD, entry)
            shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
    os.makedirs(BUILD, exist_ok=True)
    v = make_vars()
    vars_path = os.path.join(BUILD, "vars.env")
    write_env(vars_path, v)
    make_certs(os.path.join(BUILD, "certs"))

    wfs = load_workflows(os.path.join(BUILD, "seed", "workflows"))
    remapped = remap_references(os.path.join(BUILD, "seed", "workflows"), wfs)
    creds, cred_warn = credentials(wfs, v)
    with open(os.path.join(BUILD, "seed", "creds.json"), "w") as f:
        json.dump(creds, f)

    main_env, err = main_compose_env(vars_path)
    parity = {"compose_error": err, "spec_env_missing": [], "workflow_env_missing": [],
              "workflow_env_unknown": [], "credential_warnings": cred_warn,
              "workflows_without_id": [n for n, w in wfs if w.get("_e2e_assigned_id")],
              "execute_workflow_references_remapped": remapped,
              "webhook_nodes_without_webhook_id": ["%s: %s" % (n, ", ".join(w["_e2e_webhook_ids"])) for n, w in wfs if w.get("_e2e_webhook_ids")]}

    env = dict(main_env)
    for name in SPEC_ENV:
        if name not in main_env:
            parity["spec_env_missing"].append(name)
            env[name] = v[name]
    for name in sorted(env_names_used(wfs)):
        if name not in env:
            if name in v:
                parity["workflow_env_missing"].append(name)
                env[name] = v[name]
            else:
                parity["workflow_env_unknown"].append(name)

    owner_password = secrets.token_hex(12)
    env.update({
        "DB_TYPE": "postgresdb", "DB_POSTGRESDB_HOST": "postgres", "DB_POSTGRESDB_PORT": "5432",
        "DB_POSTGRESDB_DATABASE": "n8n", "DB_POSTGRESDB_USER": v["POSTGRES_USER"],
        "DB_POSTGRESDB_PASSWORD": v["POSTGRES_PASSWORD"],
        "N8N_ENCRYPTION_KEY": v["N8N_ENCRYPTION_KEY"], "WEBHOOK_URL": v["WEBHOOK_URL"],
        "N8N_INSTANCE_OWNER_MANAGED_BY_ENV": "true", "N8N_INSTANCE_OWNER_EMAIL": "e2e@example.test",
        "N8N_INSTANCE_OWNER_FIRST_NAME": "E2E", "N8N_INSTANCE_OWNER_LAST_NAME": "Owner",
        "N8N_INSTANCE_OWNER_PASSWORD_HASH": owner_hash(owner_password),
        "N8N_DIAGNOSTICS_ENABLED": "false", "N8N_VERSION_NOTIFICATIONS_ENABLED": "false",
        "N8N_TEMPLATES_ENABLED": "false", "N8N_PERSONALIZATION_ENABLED": "false",
        "NODE_EXTRA_CA_CERTS": "/certs/cert.pem", "N8N_LOG_LEVEL": "info",
    })
    env.setdefault("N8N_BLOCK_ENV_ACCESS_IN_NODE", "false")
    write_env(os.path.join(BUILD, "n8n.env"), env)
    with open(os.path.join(BUILD, "parity.json"), "w") as f:
        json.dump(parity, f, indent=1)

    print("[prepare] %d workflows, %d credentials, n8n ui/api port %s, fake control port %s" % (
        len(wfs), len(creds), v["E2E_N8N_PORT"], v["E2E_FAKE_PORT"]))
    for key in ("compose_error", "spec_env_missing", "workflow_env_missing", "workflow_env_unknown",
                "credential_warnings", "workflows_without_id", "execute_workflow_references_remapped", "webhook_nodes_without_webhook_id"):
        if parity[key]:
            print("[prepare] note %s: %s" % (key, parity[key]))


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        print("[prepare] failed: %s\n%s" % (e.cmd[:3], e.stderr), file=sys.stderr)
        sys.exit(1)
