"""The stack itself: it starts, imports and activates every workflow, the fake works, nothing leaves the machine."""
import base64
import json
import re
import subprocess

import lib


def docker_logs(name):
    r = subprocess.run(["docker", "logs", name], capture_output=True, text=True)
    return r.stdout + r.stderr


def n8n_node(js):
    r = subprocess.run(["docker", "exec", lib.N8N_CONTAINER, "node", "-e", js], capture_output=True, text=True, timeout=60)
    return r.stdout.strip()


GET_JS = """
const https = require('https');
const u = process.argv[1];
const q = https.get(u, {timeout: 6000}, res => { let b=''; res.on('data', d => b += d); res.on('end', () => console.log(res.statusCode)); });
q.on('error', e => console.log('ERR ' + e.code));
q.on('timeout', () => { q.destroy(); console.log('TIMEOUT'); });
"""


def n8n_get(url):
    r = subprocess.run(["docker", "exec", lib.N8N_CONTAINER, "node", "-e", GET_JS, url], capture_output=True, text=True, timeout=60)
    return r.stdout.strip()


def test_every_workflow_is_imported_and_activated():
    log = docker_logs(lib.N8N_CONTAINER)
    failed = re.findall(r"^\[boot\] .*FAILED.*$", log, re.M)
    assert not failed, failed
    wanted = {w for w in __import__("glob").glob(lib.REPO + "/n8n/workflows/*.json")}
    names = []
    for f in wanted:
        names.append(json.load(open(f))["name"])
    activated = set(re.findall(r'Activated workflow "([^"]+)"', log))
    assert not (set(names) - activated), "not activated: %s" % sorted(set(names) - activated)
    assert not re.findall(r"Problem activating workflow|Unable to activate|Error activating", log), "activation errors in the n8n log"


def test_workflow_files_carry_their_own_ids(parity):
    assert parity["workflows_without_id"] == [], "workflow files without an id (e2e gave the copy a made-up one)"
    assert parity["execute_workflow_references_remapped"] == [], parity["execute_workflow_references_remapped"]


def test_real_compose_passes_every_variable_the_workflows_need(parity):
    assert parity["compose_error"] is None, parity["compose_error"]
    assert parity["spec_env_missing"] == [], "docker-compose.yml does not pass these to n8n: %s" % parity["spec_env_missing"]
    assert parity["workflow_env_missing"] == [], "workflows read these but docker-compose.yml does not pass them: %s" % parity["workflow_env_missing"]
    assert parity["workflow_env_unknown"] == [], "workflows read variables nobody defines: %s" % parity["workflow_env_unknown"]
    assert parity["credential_warnings"] == [], parity["credential_warnings"]


def test_n8n_reaches_the_fake_over_tls_and_nothing_else():
    assert n8n_get("https://api.twilio.com/ping") == "404"          # answered by the fake, certificate trusted
    seen = lib.fake_requests("api.twilio.com", "/ping")
    assert seen and seen[0]["status"] == 404
    for url in ("https://example.com/", "https://sts.amazonaws.com/", "https://api.twilio.com.evil.test/"):
        out = n8n_get(url)
        assert out.startswith(("ERR", "TIMEOUT")), "%s reachable from the isolated n8n: %s" % (url, out)


def test_fake_records_and_lets_the_test_choose():
    host = {"Host": "api.twilio.com"}
    auth = {"Authorization": "Basic " + base64.b64encode((lib.V["TWILIO_ACCOUNT_SID"] + ":x").encode()).decode(),
            "Content-Type": "application/x-www-form-urlencoded"}
    url = lib.FAKE + "/2010-04-01/Accounts/%s/Messages.json" % lib.V["TWILIO_ACCOUNT_SID"]
    s, _ = lib.http("POST", url, "To=%2B9100000000042&From=%2B9100000000001&Body=hi", dict(host, **auth))
    assert s == 201
    lib.fake_config(message_fail=True)
    s, _ = lib.http("POST", url, "To=%2B9100000000042&From=%2B9100000000001&Body=hi", dict(host, **auth))
    assert s == 400
    msgs = lib.messages(to="+9100000000042")
    assert [m["status"] for m in msgs] == [201, 400]
    assert msgs[0]["form"]["Body"] == "hi"
    s, _ = lib.http("POST", url, "To=1", dict(host, Authorization="Basic " + base64.b64encode(b"bad:bad").decode()))
    assert s == 401


def test_fake_razorpay_sarvam_and_ai_gateway():
    auth = "Basic " + base64.b64encode(("%s:%s" % (lib.V["RAZORPAY_KEY_ID"], lib.V["RAZORPAY_KEY_SECRET"])).encode()).decode()
    link = lib.create_link_as_client("E2E-X", 1000)
    assert link["status"] == "created" and link["short_url"].startswith("https://")
    s, t = lib.http("GET", lib.FAKE + "/v1/payment_links/" + link["id"], headers={"Host": "api.razorpay.com", "Authorization": auth})
    assert s == 200 and json.loads(t)["status"] == "created"
    lib.razorpay_set(link_id=link["id"], status="paid")
    s, t = lib.http("GET", lib.FAKE + "/v1/payment_links/" + link["id"], headers={"Host": "api.razorpay.com", "Authorization": auth})
    assert json.loads(t)["status"] == "paid" and json.loads(t)["amount_paid"] == 1000
    s, _ = lib.http("GET", lib.FAKE + "/v1/payment_links/plink_nope", headers={"Host": "api.razorpay.com", "Authorization": auth})
    assert s == 400
    s, _ = lib.http("GET", lib.FAKE + "/v1/payment_links/" + link["id"], headers={"Host": "api.razorpay.com"})
    assert s == 401

    s, t = lib.http("POST", lib.FAKE + "/speech-to-text", "x", {"Host": "api.sarvam.ai"})
    assert s == 200 and json.loads(t)["transcript"]

    gw = {"Host": "ai-gateway.e2e.test"}
    s, t = lib.http("POST", lib.FAKE + "/analyze", {"prompt_name": "voice_analysis", "loan_id": "L", "transcript": "x"}, gw)
    assert s == 200 and json.loads(t)["reason_code"] == "INSUFFICIENT_FUNDS"
    lib.fake_config(voice_reason="CUSTOMER_STATED_ACCT_SEIZED", ai_fail=["case_analysis"])
    s, t = lib.http("POST", lib.FAKE + "/analyze", {"prompt_name": "voice_analysis", "loan_id": "L"}, gw)
    assert json.loads(t)["reason_code"] == "CUSTOMER_STATED_ACCT_SEIZED"
    s, _ = lib.http("POST", lib.FAKE + "/analyze", {"loan_id": "L"}, gw)
    assert s == 500
    s, _ = lib.http("POST", lib.FAKE + "/unknown", {}, {"Host": "evil.example.com"})
    assert s == 404


def test_database_has_the_new_objects():
    assert lib.query("SELECT to_regclass('public.case_events') AS reg")[0]["reg"]
    cols = {r["column_name"] for r in lib.query("SELECT column_name FROM information_schema.columns WHERE table_name='field_agents'")}
    assert "phone" in cols
    cols = {r["column_name"] for r in lib.query("SELECT column_name FROM information_schema.columns WHERE table_name='case_state'")}
    assert {"payment_link_id", "voice_call_attempts"} <= cols
    idx = lib.query("SELECT indexdef FROM pg_indexes WHERE tablename='case_events'")
    assert any("loan_id" in i["indexdef"] and "created_at" in i["indexdef"] for i in idx)
