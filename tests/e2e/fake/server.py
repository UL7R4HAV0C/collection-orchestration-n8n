"""One small fake for every provider the workflows talk to.

Listens on 443 (TLS, test certificate) for the provider host names and on 8080 (plain)
for the control API used by the tests.  Everything that arrives is recorded.

Providers: Twilio (messages, calls, recordings, media), Razorpay (payment links),
Sarvam (speech to text), the AI gateway (voice / OCR / case analysis), AWS (S3,
Rekognition: canned answers).  Standard library only.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "")
ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "ACe2e")
RZP_KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "")
RZP_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "")
SARVAM_KEY = os.environ.get("SARVAM_API_KEY", "")

DEFAULT_CONFIG = {
    # Twilio
    "call_outcome": "completed",   # completed | no-answer | busy | failed | none (no status callback)
    "call_delay": 1.0,             # seconds between "call placed" and the callbacks
    "call_conversation": True,     # on "completed": fetch the TwiML and answer Record/Gather
    "message_fail": False,         # True: every message answers 400; or a list of "To" numbers
    "call_create_fail": False,     # True: Calls.json answers 400
    # Sarvam
    "transcript": "Mere account mein paisa nahi tha, balance kam tha.",
    "sarvam_fail": False,
    # AI gateway: voice / OCR / case analysis
    "voice_reason": "INSUFFICIENT_FUNDS",
    "voice_confidence": "HIGH",
    "voice_explanation": "Customer said the balance was low.",
    "ocr_bank": "HDFC Bank",
    "ocr_classification": "Insufficient funds",
    "ocr_confidence": 0.93,
    "resolution_path": "NACH_REREGISTER",
    "case_summary": "Customer missed the EMI because of low balance and agreed to a new mandate.",
    "tele_brief": "Ask the customer for the bank name, last four digits and mandate type.",
    "ai_fail": False,              # True: every AI call answers 500; or a list of prompt names
    # Razorpay
    "razorpay_fail": False,        # True: creating a link answers 500
}

LOCK = threading.RLock()
STATE = {}


def reset_state():
    with LOCK:
        STATE.clear()
        STATE.update({
            "seq": 0,
            "requests": [],
            "callbacks": [],       # what the fake (acting as Twilio) sent to n8n and what n8n answered
            "links": {},           # plink id -> dict
            "config": dict(DEFAULT_CONFIG),
        })


reset_state()


def next_id(prefix):
    with LOCK:
        STATE["seq"] += 1
        return "%s%04d" % (prefix, STATE["seq"])


def cfg(key):
    with LOCK:
        return STATE["config"].get(key)


def twilio_signature(url, params):
    data = url + "".join(k + str(params[k]) for k in sorted(params))
    digest = hmac.new(AUTH_TOKEN.encode(), data.encode(), hashlib.sha1).digest()
    return base64.b64encode(digest).decode()


def post_signed(url, params, step):
    """Send a Twilio style callback to n8n and return (status, body)."""
    body = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/x-www-form-urlencoded",
        "X-Twilio-Signature": twilio_signature(url, params),
    })
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            status, text = r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        status, text = 0, "ERR %s" % e
    with LOCK:
        STATE["callbacks"].append({"ts": time.time(), "step": step, "url": url, "params": params,
                                   "status": status, "response": text[:2000]})
    return status, text


ATTR = re.compile(r'(\w+)\s*=\s*"([^"]*)"')


def attrs(tag_text):
    out = {}
    for k, v in ATTR.findall(tag_text):
        out[k] = v.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
    return out


def absolute(base, ref):
    return urllib.parse.urljoin(base, ref)


def run_call(call):
    """Play the part of Twilio after a call was created."""
    time.sleep(float(cfg("call_delay") or 0))
    outcome = cfg("call_outcome")
    base = {"CallSid": call["sid"], "AccountSid": ACCOUNT_SID, "From": call["from"], "To": call["to"],
            "Direction": "outbound-api", "ApiVersion": "2010-04-01"}
    if outcome == "completed" and cfg("call_conversation"):
        try:
            converse(call, base)
        except Exception as e:  # noqa: BLE001
            with LOCK:
                STATE["callbacks"].append({"ts": time.time(), "step": "converse-error", "url": "",
                                           "params": {}, "status": 0, "response": repr(e)})
    cb = call.get("status_callback")
    if cb and outcome != "none":
        params = dict(base, CallStatus=outcome, CallDuration="42" if outcome == "completed" else "0")
        post_signed(cb, params, "call-status")


def converse(call, base):
    twiml = call.get("twiml")
    url = call.get("url")
    where = url
    if not twiml and url:
        status, twiml = post_signed(url, dict(base, CallStatus="in-progress"), "twiml-fetch")
        where = url
    for _ in range(6):  # follow at most six TwiML documents
        if not twiml:
            return
        nxt = None
        rec = re.search(r"<Record\b([^>]*)>", twiml)
        gat = re.search(r"<Gather\b([^>]*)>", twiml)
        red = re.search(r"<Redirect[^>]*>([^<]+)</Redirect>", twiml)
        if rec:
            a = attrs(rec.group(1))
            rid = next_id("RE")
            params = dict(base, RecordingSid=rid, RecordingDuration="9", RecordingStatus="completed",
                          RecordingUrl="https://api.twilio.com/2010-04-01/Accounts/%s/Recordings/%s" % (ACCOUNT_SID, rid))
            if a.get("recordingStatusCallback"):
                post_signed(absolute(where, a["recordingStatusCallback"]), params, "recording-status")
            if a.get("action"):
                status, nxt = post_signed(absolute(where, a["action"]), dict(params, Digits="hangup"), "record-action")
                where = absolute(where, a["action"])
        elif gat:
            a = attrs(gat.group(1))
            if a.get("action"):
                status, nxt = post_signed(absolute(where, a["action"]),
                                          dict(base, SpeechResult=cfg("transcript") or "", Digits=""), "gather-action")
                where = absolute(where, a["action"])
        elif red:
            where = absolute(where, red.group(1).strip())
            status, nxt = post_signed(where, dict(base, CallStatus="in-progress"), "redirect")
        twiml = nxt


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    # ---- plumbing -------------------------------------------------
    def read_body(self):
        n = int(self.headers.get("content-length") or 0)
        return self.rfile.read(n) if n else b""

    def reply(self, status, obj=None, raw=None, ctype="application/json"):
        data = raw if raw is not None else json.dumps(obj if obj is not None else {}).encode()
        if isinstance(data, str):
            data = data.encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)
        self.last_status = status

    def handle_any(self):
        self.last_status = 0
        raw = self.read_body()
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path.startswith("/__control/"):
            return self.control(parsed, raw)
        host = (self.headers.get("host") or "").split(":")[0].lower()
        ctype = (self.headers.get("content-type") or "").lower()
        form = None
        js = None
        if "application/x-www-form-urlencoded" in ctype:
            form = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True).items()}
        elif "json" in ctype:
            try:
                js = json.loads(raw.decode("utf-8", "replace") or "null")
            except ValueError:
                js = None
        auth_user = None
        authz = self.headers.get("authorization") or ""
        if authz.lower().startswith("basic "):
            try:
                auth_user = base64.b64decode(authz[6:]).decode().split(":", 1)[0]
            except Exception:  # noqa: BLE001
                auth_user = "?"
        with LOCK:
            rec = {"id": len(STATE["requests"]) + 1, "ts": time.time(), "host": host, "method": self.command,
                   "path": parsed.path, "query": parsed.query, "content_type": ctype, "auth_user": auth_user,
                   "api_key_header": self.headers.get("api-subscription-key") or self.headers.get("x-api-key"),
                   "amz_target": self.headers.get("x-amz-target"),
                   "form": form, "json": js, "body_len": len(raw),
                   "body": raw[:6000].decode("utf-8", "replace"), "status": None}
            STATE["requests"].append(rec)
        try:
            self.route(rec, host, parsed, form, js, auth_user)
        except Exception as e:  # noqa: BLE001
            if not self.last_status:
                self.reply(500, {"error": "fake crashed: %r" % e})
        finally:
            rec["status"] = self.last_status

    do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = do_PATCH = handle_any

    # ---- routing --------------------------------------------------
    def route(self, rec, host, parsed, form, js, auth_user):
        path = parsed.path
        if host == "api.twilio.com":
            return self.twilio(rec, path, form, auth_user)
        if host == "api.razorpay.com":
            return self.razorpay(rec, path, js, auth_user)
        if host == "api.sarvam.ai":
            return self.sarvam(rec)
        if host == "ai-gateway.e2e.test":
            return self.gateway(rec, js)
        if host.endswith("amazonaws.com"):
            return self.aws(rec, host)
        self.reply(404, {"error": "unexpected host %s" % host})

    def twilio(self, rec, path, form, auth_user):
        m = re.match(r"^/2010-04-01/Accounts/([^/]+)/(Messages|Calls)\.json$", path)
        if m and self.command == "POST":
            if auth_user != ACCOUNT_SID:
                return self.reply(401, {"code": 20003, "message": "Authenticate", "status": 401})
            form = form or {}
            if m.group(2) == "Messages":
                fail = cfg("message_fail")
                if fail is True or (isinstance(fail, list) and form.get("To") in fail):
                    return self.reply(400, {"code": 21211, "message": "Invalid 'To' Phone Number", "status": 400})
                sid = next_id("SM")
                return self.reply(201, {"sid": sid, "status": "queued", "to": form.get("To"), "from": form.get("From"),
                                        "body": form.get("Body"), "account_sid": ACCOUNT_SID})
            if cfg("call_create_fail"):
                return self.reply(400, {"code": 21211, "message": "Invalid 'To' Phone Number", "status": 400})
            sid = next_id("CA")
            call = {"sid": sid, "to": form.get("To", ""), "from": form.get("From", ""), "url": form.get("Url"),
                    "twiml": form.get("Twiml"), "status_callback": form.get("StatusCallback")}
            threading.Thread(target=run_call, args=(call,), daemon=True).start()
            return self.reply(201, {"sid": sid, "status": "queued", "to": call["to"], "from": call["from"],
                                    "account_sid": ACCOUNT_SID})
        if "/Recordings/" in path or "/Media/" in path:
            ctype = "audio/mpeg" if "/Recordings/" in path else "image/jpeg"
            return self.reply(200, raw=b"FAKE-MEDIA-BYTES-" + path.encode(), ctype=ctype)
        self.reply(404, {"code": 20404, "message": "not found", "status": 404})

    def razorpay_auth_ok(self, auth_user):
        return auth_user == RZP_KEY_ID and RZP_KEY_ID != ""

    def razorpay(self, rec, path, js, auth_user):
        if not self.razorpay_auth_ok(auth_user):
            return self.reply(401, {"error": {"code": "BAD_REQUEST_ERROR", "description": "Authentication failed"}})
        if path.rstrip("/") == "/v1/payment_links" and self.command == "POST":
            if cfg("razorpay_fail"):
                return self.reply(500, {"error": {"code": "SERVER_ERROR", "description": "fake failure"}})
            js = js or {}
            ref = js.get("reference_id", "")
            if len(str(ref)) > 40:   # Razorpay's real limit
                return self.reply(400, {"error": {"code": "BAD_REQUEST_ERROR",
                                                  "description": "reference_id must be at most 40 characters"}})
            exp = js.get("expire_by")
            if exp is not None and (not isinstance(exp, int) or exp < time.time() + 15 * 60):   # Razorpay: at least 15 minutes ahead
                return self.reply(400, {"error": {"code": "BAD_REQUEST_ERROR",
                                                  "description": "expire_by must be a Unix time at least 15 minutes ahead"}})
            lid = next_id("plink_E2E")
            link = {"id": lid, "short_url": "https://rzp.io/i/%s" % lid[-8:], "status": "created",
                    "amount": js.get("amount"), "amount_paid": 0, "currency": js.get("currency", "INR"),
                    "reference_id": js.get("reference_id", ""), "description": js.get("description", ""),
                    "notes": js.get("notes") or {}, "expire_by": js.get("expire_by"), "_created_with": js}
            with LOCK:
                STATE["links"][lid] = link
            return self.reply(200, public_link(link))
        m = re.match(r"^/v1/payment_links/([^/]+)/?$", path)
        if m and self.command == "GET":
            with LOCK:
                link = STATE["links"].get(m.group(1))
            if not link:
                return self.reply(400, {"error": {"code": "BAD_REQUEST_ERROR",
                                                  "description": "The id provided does not exist"}})
            return self.reply(200, public_link(link))
        self.reply(404, {"error": {"code": "BAD_REQUEST_ERROR", "description": "The requested URL was not found"}})

    def sarvam(self, rec):
        if cfg("sarvam_fail"):
            return self.reply(500, {"error": {"message": "fake failure"}})
        self.reply(200, {"request_id": next_id("sarvam-"), "transcript": cfg("transcript"), "language_code": "hi-IN"})

    def gateway(self, rec, js):
        js = js if isinstance(js, dict) else {}
        name = js.get("prompt_name", "case_analysis")
        fail = cfg("ai_fail")
        if fail is True or (isinstance(fail, list) and name in fail):
            return self.reply(500, {"error": "fake AI failure"})
        loan = js.get("loan_id")
        if not loan:
            return self.reply(400, {"error": "Missing required field: loan_id"})
        if name == "voice_analysis":
            return self.reply(200, {"loan_id": loan, "reason_code": cfg("voice_reason"),
                                    "confidence": cfg("voice_confidence"), "explanation": cfg("voice_explanation"),
                                    "transcript": js.get("transcript", ""), "s3_url": ""})
        if name == "ocr_analysis":
            return self.reply(200, {"loan_id": loan, "ocr_bank_detected": cfg("ocr_bank"),
                                    "ocr_classification": cfg("ocr_classification"),
                                    "ocr_confidence": float(cfg("ocr_confidence")), "explanation": "fake"})
        return self.reply(200, {"loan_id": loan, "ai_resolution_path": cfg("resolution_path"),
                                "ai_case_summary": cfg("case_summary"), "tele_brief": cfg("tele_brief"),
                                "priority": "MEDIUM"})

    def aws(self, rec, host):
        if host.startswith("rekognition"):
            lines = ["Payment failed", "Insufficient balance", "HDFC Bank"]
            return self.reply(200, ctype="application/x-amz-json-1.1", obj={"TextDetections": [
                {"DetectedText": t, "Type": "LINE", "Confidence": 99.0, "Id": i} for i, t in enumerate(lines)]})
        if "location" in urllib.parse.urlsplit(self.path).query:   # the S3 node asks for the bucket region first
            return self.reply(200, ctype="application/xml", raw='<?xml version="1.0" encoding="UTF-8"?>'
                              '<LocationConstraint xmlns="http://s3.amazonaws.com/doc/2006-03-01/">ap-south-1</LocationConstraint>')
        self.reply(200, raw="<?xml version=\"1.0\"?><Result/>", ctype="application/xml")

    # ---- control API ----------------------------------------------
    def control(self, parsed, raw):
        path = parsed.path[len("/__control"):]
        q = urllib.parse.parse_qs(parsed.query)
        body = {}
        if raw:
            try:
                body = json.loads(raw.decode())
            except ValueError:
                return self.reply(400, {"error": "bad json"})
        if path == "/health":
            return self.reply(200, {"ok": True})
        if path == "/requests":
            with LOCK:
                items = list(STATE["requests"])
            if "host" in q:
                items = [r for r in items if r["host"] == q["host"][0]]
            if "path" in q:
                items = [r for r in items if q["path"][0] in r["path"]]
            return self.reply(200, items)
        if path == "/callbacks":
            with LOCK:
                return self.reply(200, list(STATE["callbacks"]))
        if path == "/reset":
            reset_state()
            return self.reply(200, {"ok": True})
        if path == "/config":
            with LOCK:
                if self.command == "POST":
                    for k, v in body.items():
                        if k not in DEFAULT_CONFIG:
                            return self.reply(400, {"error": "unknown config key %s" % k})
                    STATE["config"].update(body)
                return self.reply(200, STATE["config"])
        if path == "/razorpay/links":
            with LOCK:
                return self.reply(200, [public_link(l) for l in STATE["links"].values()])
        if path == "/razorpay/set" and self.command == "POST":
            # body: {"link_id": "plink_..." | "last": true | "loan_id": "...", "status": "paid", "amount_paid": N (optional)}
            with LOCK:
                link = pick_link(body)
                if not link:
                    return self.reply(404, {"error": "no such link"})
                link["status"] = body.get("status", "paid")
                if "amount_paid" in body:
                    link["amount_paid"] = body["amount_paid"]
                elif link["status"] == "paid":
                    link["amount_paid"] = link["amount"]
                return self.reply(200, public_link(link))
        self.reply(404, {"error": "unknown control path %s" % path})


def pick_link(body):
    links = STATE["links"]
    if body.get("link_id"):
        return links.get(body["link_id"])
    items = list(links.values())
    if body.get("loan_id"):
        items = [l for l in items if body["loan_id"] in json.dumps(l["_created_with"])]
    return items[-1] if items else None


def public_link(link):
    return {k: v for k, v in link.items() if not k.startswith("_")}


def serve(port, tls):
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    srv.daemon_threads = True
    if tls:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain("/certs/cert.pem", "/certs/key.pem")
        srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    srv.serve_forever()


if __name__ == "__main__":
    threading.Thread(target=serve, args=(8080, False), daemon=True).start()
    print("fake provider server up", flush=True)
    serve(443, True)
