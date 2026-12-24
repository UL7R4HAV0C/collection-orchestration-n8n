"""Helpers shared by the tests: database, webhooks, the fake provider server, waiting."""
import base64
import glob
import hashlib
import hmac
import itertools
import json
import os
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BUILD = os.path.join(HERE, "build")


def _read_env(path):
    out = {}
    with open(path) as f:
        for line in f:
            line = line.rstrip("\n")
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                out[k] = v
    return out


V = _read_env(os.path.join(BUILD, "vars.env")) if os.path.exists(os.path.join(BUILD, "vars.env")) else {}
N8N = "http://127.0.0.1:%s" % V.get("E2E_N8N_PORT", "0")
FAKE = "http://127.0.0.1:%s" % V.get("E2E_FAKE_PORT", "0")
PG = "collections-e2e-postgres"
N8N_CONTAINER = "collections-e2e-n8n"

WEBHOOK_URL = V.get("WEBHOOK_URL", "").rstrip("/")
PAYMENT_WAIT = float(V.get("PAYMENT_WAIT_SECONDS", "8"))
CALL_RETRY = float(V.get("CALL_RETRY_MINUTES", "0.1")) * 60
STAFF = {"supervisor": V.get("SUPERVISOR_PHONE"), "tele": V.get("TELE_CALLER_PHONE"),
         "agent_env": V.get("FIELD_AGENT_PHONE")}
AGENT_DB_PHONE = "+910000000094"
PAID = ("COLLECTED", "REHAB_ALLOCATED", "NACH_REREGISTERED", "NEXT_CYCLE", "CLOSED")

# ---------------------------------------------------------------- database


def lit(v):
    """SQL literal for values the tests write themselves."""
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def psql(sql):
    r = subprocess.run(["docker", "exec", PG, "psql", "-U", V["POSTGRES_USER"], "-d", "n8n", "-X", "-At",
                        "-v", "ON_ERROR_STOP=1", "-c", sql], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("psql failed: %s\n%s" % (r.stderr.strip(), sql[:300]))
    return r.stdout


def query(sql):
    out = psql("SELECT coalesce(json_agg(t), '[]'::json) FROM (%s) t" % sql.rstrip().rstrip(";"))
    return json.loads(out)


def execute(sql):
    psql(sql)


def snapshot():
    """Everything a refused request must leave alone."""
    def part(t, order):
        return "(SELECT coalesce(json_agg(x), '[]'::json) FROM (SELECT * FROM %s ORDER BY %s) x)" % (t, order)
    out = psql("SELECT json_build_object('case_state', %s, 'loan_accounts', %s, 'field_agents', %s)" % (
        part("case_state", "loan_id, emi_due_date, created_at"), part("loan_accounts", "loan_id"), part("field_agents", "name")))
    return json.loads(out)


def tables_intact():
    for t in ("case_state", "loan_accounts", "field_agents", "case_events"):
        assert query("SELECT to_regclass('public.%s') AS reg" % t)[0]["reg"], "table %s is gone" % t


def reset_db():
    execute("""
      UPDATE field_agents SET current_case_id = NULL, available = TRUE;
      DELETE FROM case_events;
      DELETE FROM case_state;
      DELETE FROM loan_accounts;
      INSERT INTO field_agents (name, lat, lng, available, phone)
        VALUES ('Ramesh', 12.9716, 77.5946, TRUE, %s)
        ON CONFLICT (name) DO UPDATE SET available = TRUE, current_case_id = NULL, phone = EXCLUDED.phone;
    """ % lit(AGENT_DB_PHONE))


def running_executions():
    return int(psql("SELECT count(*) FROM execution_entity WHERE status IN ('new','running','waiting')").strip())


def quiesce(timeout=120):
    """Wait until n8n has no running execution, so one test does not leak into the next."""
    end = time.time() + timeout
    while time.time() < end:
        if running_executions() == 0:
            return True
        time.sleep(1)
    return False


_counter = itertools.count(1)
CUSTOMER_PHONES = set()
TEST_PHONES = set()     # customer numbers of the cases the running test made (conftest empties it before each test)


class Case:
    def __init__(self, loan_id, phone):
        self.loan_id = loan_id
        self.phone = phone

    def row(self):
        rows = query("SELECT * FROM case_state WHERE loan_id = %s ORDER BY emi_due_date DESC, created_at DESC" % lit(self.loan_id))
        return rows[0] if rows else None

    @property
    def status(self):
        r = self.row()
        return r["case_status"] if r else None

    def events(self, kind=None):
        sql = "SELECT kind, detail, ok, created_at FROM case_events WHERE loan_id = %s" % lit(self.loan_id)
        if kind:
            sql += " AND kind = %s" % lit(kind)
        return query(sql + " ORDER BY id")


def make_cases(specs):
    """Create several loans and cases with one database call. specs: list of dicts (status=..., other columns;
    loan_id=... to choose the loan id, otherwise E2E-nnn)."""
    sql, cases = [], []
    for spec in specs:
        spec = dict(spec)
        status = spec.pop("status", "PRE_DUE")
        emi_due_date = spec.pop("emi_due_date", "2026-12-15")
        emi_amount = spec.pop("emi_amount", 12400)
        n = next(_counter)
        loan_id = spec.pop("loan_id", None) or "E2E-%03d" % n
        phone = "+91000000%04d" % (10 + n)
        CUSTOMER_PHONES.add(phone)
        TEST_PHONES.add(phone)
        sql.append("INSERT INTO loan_accounts (loan_id, customer_name, customer_phone, customer_whatsapp, emi_amount, emi_due_date, nach_bank, nach_account_last4) "
                   "VALUES (%s, %s, %s, %s, %s, %s, 'HDFC', '1234')" % (
                       lit(loan_id), lit("Test Customer %d" % n), lit(phone), lit(phone), emi_amount, lit(emi_due_date)))
        base = {"loan_id": loan_id, "customer_name": "Test Customer %d" % n, "customer_phone": phone,
                "customer_whatsapp": phone, "emi_amount": emi_amount, "emi_due_date": emi_due_date, "case_status": status}
        base.update(spec)
        sql.append("INSERT INTO case_state (%s) VALUES (%s)" % (", ".join(base), ", ".join(lit(v) for v in base.values())))
        cases.append(Case(loan_id, phone))
    execute(";\n".join(sql))
    return cases


def make_case(status="PRE_DUE", **cols):
    return make_cases([dict(cols, status=status)])[0]


# ---------------------------------------------------------------- http


def http(method, url, body=None, headers=None, timeout=90):
    data = None
    hdrs = dict(headers or {})
    if body is not None:
        if isinstance(body, (dict, list)):
            data = json.dumps(body).encode()
            hdrs.setdefault("Content-Type", "application/json")
        elif isinstance(body, str):
            data = body.encode()
        else:
            data = body
    req = urllib.request.Request(url, data=data, method=method, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def hook(path, body=None, key="valid", method="POST", timeout=90):
    """POST JSON to /webhook/<path> the way the backend does. key: 'valid', None (no header) or a string."""
    headers = {}
    if key == "valid":
        headers["x-internal-key"] = V["INTERNAL_WEBHOOK_KEY"]
    elif key is not None:
        headers["x-internal-key"] = key
    return http(method, "%s/webhook/%s" % (N8N, path), body if body is not None else {}, headers, timeout)


def twilio_signature(url, params, token=None):
    data = url + "".join(k + str(params[k]) for k in sorted(params))
    digest = hmac.new((token or V["TWILIO_AUTH_TOKEN"]).encode(), data.encode(), hashlib.sha1).digest()
    return base64.b64encode(digest).decode()


def twilio_post(path, params, query_string="", signature="valid"):
    """POST a form to /webhook/<path> as Twilio would. signature: valid | none | wrong-token | tampered | garbage."""
    signed_url = "%s/webhook/%s%s" % (WEBHOOK_URL, path, ("?" + query_string) if query_string else "")
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    sent = dict(params)
    if signature == "valid":
        headers["X-Twilio-Signature"] = twilio_signature(signed_url, params)
    elif signature == "wrong-token":
        headers["X-Twilio-Signature"] = twilio_signature(signed_url, params, token="not-the-token")
    elif signature == "tampered":
        headers["X-Twilio-Signature"] = twilio_signature(signed_url, params)
        sent["Body"] = sent.get("Body", "") + " tampered"
    elif signature == "garbage":
        headers["X-Twilio-Signature"] = "AAAA"
    url = "%s/webhook/%s%s" % (N8N, path, ("?" + query_string) if query_string else "")
    return http("POST", url, urllib.parse.urlencode(sent), headers)


# ---------------------------------------------------------------- fake provider server


def fake(method, path, body=None):
    status, text = http(method, FAKE + "/__control" + path, body)
    assert status == 200, "fake %s %s -> %s %s" % (method, path, status, text)
    return json.loads(text)


def fake_reset():
    fake("POST", "/reset")


def fake_config(**kw):
    return fake("POST", "/config", kw)


def fake_requests(host=None, path=None):
    q = []
    if host:
        q.append("host=" + host)
    if path:
        q.append("path=" + urllib.parse.quote(path))
    return fake("GET", "/requests" + ("?" + "&".join(q) if q else ""))


def twilio_requests():
    return fake_requests("api.twilio.com")


def messages(to=None):
    out = [r for r in twilio_requests() if r["path"].endswith("/Messages.json") and r["method"] == "POST"]
    if to:
        out = [r for r in out if (r["form"] or {}).get("To", "").replace("whatsapp:", "") == to]
    return out


def calls(to=None):
    out = [r for r in twilio_requests() if r["path"].endswith("/Calls.json") and r["method"] == "POST"]
    if to:
        out = [r for r in out if (r["form"] or {}).get("To", "").replace("whatsapp:", "") == to]
    return out


def body_of(req):
    f = req["form"] or {}
    return f.get("Body") or f.get("Twiml") or ""


def razorpay_links():
    return fake("GET", "/razorpay/links")


def razorpay_set(**kw):
    return fake("POST", "/razorpay/set", kw)


def create_link_as_client(loan_id, amount_paise=1240000):
    """Create a Razorpay link on the fake the way our workflow would (staging for the forged payment tests).
    The control port routes provider requests by Host header, so no TLS is needed from the host."""
    auth = base64.b64encode(("%s:%s" % (V["RAZORPAY_KEY_ID"], V["RAZORPAY_KEY_SECRET"])).encode()).decode()
    status, text = http("POST", FAKE + "/v1/payment_links", {
        "amount": amount_paise, "currency": "INR", "reference_id": loan_id + "-staged",
        "notes": {"loan_id": loan_id}}, {"Host": "api.razorpay.com", "Authorization": "Basic " + auth})
    assert status == 200, (status, text)
    return json.loads(text)


def razorpay_event(link, paid_amount=None, claimed_loan=None):
    """The body of a payment_link.paid webhook, as Razorpay would send it."""
    amount = link["amount"] if paid_amount is None else paid_amount
    loan = claimed_loan or (link.get("notes") or {}).get("loan_id")
    return {"entity": "event", "event": "payment_link.paid", "account_id": "acc_E2E",
            "payload": {
                "payment_link": {"entity": {"id": link["id"], "status": "paid", "amount": link["amount"],
                                            "amount_paid": amount, "reference_id": link.get("reference_id"),
                                            "notes": {"loan_id": loan}}},
                "payment": {"entity": {"id": "pay_E2E0001", "amount": amount, "status": "captured",
                                       "notes": {"loan_id": loan}}}}}


def pay_link(link):
    """The customer pays a Razorpay link in full: the fake marks it paid and the webhook arrives (it carries no key)."""
    razorpay_set(link_id=link["id"], status="paid")
    status, text = hook("razorpay-payment", razorpay_event(link), key=None)
    assert 200 <= status < 300, (status, text)


def send_screenshot(phone, media_path="Messages/MM1/Media/ME1"):
    """The customer sends an image on WhatsApp: a signed form, as Twilio would post it."""
    sid = V["TWILIO_ACCOUNT_SID"]
    params = {"MessageSid": "MM00000000000000000000000000000001", "AccountSid": sid,
              "From": "whatsapp:" + phone, "To": "whatsapp:" + V["TWILIO_WHATSAPP_NUMBER"], "Body": "", "NumMedia": "1",
              "MediaUrl0": "https://api.twilio.com/2010-04-01/Accounts/%s/%s" % (sid, media_path),
              "MediaContentType0": "image/jpeg"}
    return twilio_post("whatsapp-inbound", params)


def gateway_requests(prompt_name):
    """What n8n sent to the fake AI service for one prompt (voice_analysis, ocr_analysis, case_analysis)."""
    return [r for r in fake_requests("ai-gateway.e2e.test")
            if (r["json"] or {}).get("prompt_name", "case_analysis") == prompt_name]


# ---------------------------------------------------------------- waiting


def wait_for(fn, timeout, what, interval=1.0):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        last = fn()
        if last:
            return last
        time.sleep(interval)
    raise AssertionError("timed out after %ss waiting for %s" % (timeout, what))


def wait_status(case, statuses, timeout=90):
    if isinstance(statuses, str):
        statuses = (statuses,)
    try:
        wait_for(lambda: case.status in statuses, timeout, "%s to reach %s" % (case.loan_id, "/".join(statuses)))
    except AssertionError:
        raise AssertionError("%s did not reach %s within %ss; status is %s; events: %s" % (
            case.loan_id, "/".join(statuses), timeout, case.status,
            [(e["kind"], e["detail"], e["ok"]) for e in case.events()]))


def webhook_paths():
    """(path, method) of every webhook node in the workflow files of the repository."""
    out = []
    for f in sorted(glob.glob(os.path.join(REPO, "n8n", "workflows", "*.json"))):
        with open(f) as fh:
            wf = json.load(fh)
        for n in wf.get("nodes", []):
            if n.get("type") == "n8n-nodes-base.webhook":
                p = n["parameters"]
                out.append((p.get("path"), (p.get("httpMethod") or "GET").upper(), os.path.basename(f)))
    return out
