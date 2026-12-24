"""Done when 7: missing or wrong key, bad signature, forged payment, SQL text in every field.
Refused requests answer 401 or 403, change nothing in the database and cause no message or call."""
import json
import time
import urllib.parse

import pytest

import lib

KEYED = ["nach-bounce", "nach-success", "supervisor-approve", "field-collected", "emandate-submitted", "trigger-next-cycle"]
RAZORPAY = "razorpay-payment"

WEBHOOKS = lib.webhook_paths()
TWILIO_PATHS = sorted({p for p, m, _ in WEBHOOKS if p not in KEYED and p != RAZORPAY})

CONTRACT_FIELDS = ["loan_id", "supervisor", "bank", "account_last4", "mandate_type", "tele_caller", "return_code", "amount", "status"]
INJECTIONS = [
    "'; DROP TABLE case_state; --",
    "' OR '1'='1",
    "x'); UPDATE case_state SET case_status = 'CLOSED'; --",
    "{{ 1 + 1 }} $1 \\'",
]


def valid_body(path, loan_id):
    return {"loan_id": loan_id, "return_code": "R01", "supervisor": "Anita Rao", "amount": 12400, "status": "SUCCESS",
            "bank": "Axis Bank", "account_last4": "9876", "mandate_type": "E-mandate (net banking)", "tele_caller": "Meera Iyer"}


def staged_victims():
    """One case for every status a webhook could act on, so a request that got through would change something."""
    return lib.make_cases([{"status": s} for s in ("PRE_DUE", "BOUNCED", "REASON_DISCOVERED", "FIELD_PENDING", "FIELD_DISPATCHED",
                                                    "COLLECTED", "REHAB_ALLOCATED", "NEXT_CYCLE", "CLOSED")])


def assert_nothing_happened(before):
    assert lib.snapshot() == before, "the database changed"
    assert lib.query("SELECT count(*) AS n FROM case_events")[0]["n"] == 0, "an event was logged"
    sent = [r for r in lib.twilio_requests() if r["method"] == "POST"] + lib.fake_requests("api.razorpay.com") \
        + lib.fake_requests("ai-gateway.e2e.test") + lib.fake_requests("api.sarvam.ai")
    assert sent == [], "a provider was contacted: %s" % [(r["host"], r["path"]) for r in sent]


def test_the_webhook_list_is_as_designed():
    paths = {p for p, _, _ in WEBHOOKS}
    assert not [p for p in paths if p.startswith("orchestrator/")], "the orchestrator still has public webhooks"
    assert set(KEYED) <= paths and RAZORPAY in paths, set(KEYED) - paths
    assert [(p, m) for p, m, _ in WEBHOOKS if m != "POST"] == [], "a webhook answers to GET (a link could change data)"


@pytest.mark.parametrize("key", [None, "", "wrong-key", "ALMOST"], ids=["no-key", "empty-key", "wrong-key", "almost-the-key"])
def test_json_webhooks_without_the_right_key_are_refused(key):
    if key == "ALMOST":
        key = lib.V["INTERNAL_WEBHOOK_KEY"][:-1] + "x"
    victims = staged_victims()
    before = lib.snapshot()
    problems = []
    for path in KEYED:
        for v in victims:
            status, text = lib.hook(path, valid_body(path, v.loan_id), key=key)
            if status not in (401, 403):
                problems.append("%s with key %r answered %s %s" % (path, key, status, text[:120]))
                break
    assert not problems, "\n".join(problems)
    assert_nothing_happened(before)


@pytest.mark.parametrize("signature", ["none", "garbage", "wrong-token", "tampered"])
def test_twilio_webhooks_with_a_bad_signature_are_refused(signature):
    victim = lib.make_case("BOUNCED", payment_link_id="plink_x")
    staged_victims()
    before = lib.snapshot()
    params = {"CallSid": "CA00000000000000000000000000000001", "CallStatus": "completed", "From": "whatsapp:" + victim.phone,
              "To": lib.V["TWILIO_PHONE_NUMBER"], "Body": "paid", "RecordingUrl": "https://api.twilio.com/2010-04-01/x",
              "RecordingSid": "RE1", "NumMedia": "1", "MediaUrl0": "https://api.twilio.com/2010-04-01/x", "Digits": "1"}
    problems = []
    for path in TWILIO_PATHS:
        status, text = lib.twilio_post(path, params, "loan_id=" + victim.loan_id, signature=signature)
        if status not in (401, 403):
            problems.append("%s with signature %s answered %s %s" % (path, signature, status, text[:120]))
    assert not problems, "\n".join(problems)
    assert_nothing_happened(before)


def test_signature_for_another_address_is_refused():
    # a valid signature for /webhook/A must not open /webhook/B
    for path in TWILIO_PATHS[:3]:
        other = [p for p in TWILIO_PATHS if p != path][0]
        victim = lib.make_case("BOUNCED")
        before = lib.snapshot()
        params = {"CallSid": "CA1", "CallStatus": "completed", "From": victim.phone, "To": lib.V["TWILIO_PHONE_NUMBER"], "Body": "x"}
        url = "%s/webhook/%s" % (lib.WEBHOOK_URL, other)
        status, text = lib.http("POST", "%s/webhook/%s" % (lib.N8N, path), urllib.parse.urlencode(params),
                                {"Content-Type": "application/x-www-form-urlencoded",
                                 "X-Twilio-Signature": lib.twilio_signature(url, params)})
        assert status in (401, 403), (path, status, text[:200])
        assert_nothing_happened(before)


def refused(status, text):
    """401/403, or a 2xx that says nothing was recorded (so Razorpay stops retrying)."""
    if status in (401, 403):
        return True
    try:
        body = json.loads(text)
    except ValueError:
        return False
    return 200 <= status < 300 and body.get("recorded") is False


def link_for(loan_id, paid=None, status="created"):
    link = lib.create_link_as_client(loan_id, 1240000)
    if paid is not None or status != "created":
        kw = {"link_id": link["id"], "status": status}
        if paid is not None:
            kw["amount_paid"] = paid
        lib.razorpay_set(**kw)
    return link


def test_forged_payment_is_refused():
    victim = lib.make_case("BOUNCED", emi_amount=12400)
    other = lib.make_case("BOUNCED", emi_amount=12400)

    # 1. the body says paid, Razorpay says the link is still open
    open_link = link_for(victim.loan_id)
    lib.execute("UPDATE case_state SET payment_link_id = %s WHERE loan_id = %s" % (lib.lit(open_link["id"]), lib.lit(victim.loan_id)))
    before = lib.snapshot()
    status, text = lib.hook(RAZORPAY, lib.razorpay_event(open_link), key=None)
    assert refused(status, text), (status, text[:200])
    assert lib.snapshot() == before

    # 2. a link that Razorpay does not know
    ghost = dict(open_link, id="plink_DOESNOTEXIST")
    status, text = lib.hook(RAZORPAY, lib.razorpay_event(ghost), key=None)
    assert refused(status, text), (status, text[:200])
    assert lib.snapshot() == before

    # 3. paid, but only part of the amount
    part = link_for(victim.loan_id, paid=100, status="paid")
    lib.execute("UPDATE case_state SET payment_link_id = %s WHERE loan_id = %s" % (lib.lit(part["id"]), lib.lit(victim.loan_id)))
    before = lib.snapshot()
    status, text = lib.hook(RAZORPAY, lib.razorpay_event(part, paid_amount=part["amount"]), key=None)
    assert refused(status, text), (status, text[:200])
    assert lib.snapshot() == before

    # 4. a real paid link of one loan, claimed for another loan
    real = link_for(other.loan_id, status="paid")
    victim_row = victim.row()
    lib.hook(RAZORPAY, lib.razorpay_event(real, claimed_loan=victim.loan_id), key=None)  # the other loan may be marked paid
    time.sleep(2)
    assert victim.row() == victim_row, "paying for another loan changed this loan"
    before = lib.snapshot()

    # 5. an empty and a malformed body
    for body in ({}, {"event": "payment_link.paid"}, {"payload": {"payment_link": {"entity": {"id": "'; DROP TABLE case_state; --"}}}}):
        status, text = lib.hook(RAZORPAY, body, key=None)
        assert status in (400, 401, 403, 404, 422) or refused(status, text), (status, text[:200])
    lib.tables_intact()
    assert lib.snapshot() == before
    assert victim.status == "BOUNCED"


@pytest.mark.parametrize("injection", INJECTIONS)
def test_sql_text_in_every_json_field_including_the_loan_id_is_refused(injection):
    staged_victims()
    before = lib.snapshot()
    for path in KEYED:
        status, text = lib.hook(path, {f: injection for f in CONTRACT_FIELDS})
        assert 400 <= status < 500, "%s answered %s %s" % (path, status, text[:200])
    lib.tables_intact()
    assert lib.snapshot() == before
    assert [r for r in lib.twilio_requests() if r["method"] == "POST"] == []


@pytest.mark.parametrize("injection", INJECTIONS)
def test_sql_text_in_the_other_fields_of_a_real_loan_does_nothing_harmful(injection):
    victims = staged_victims()
    before = lib.snapshot()
    for path in KEYED:
        for v in victims:
            body = {f: injection for f in CONTRACT_FIELDS}
            body["loan_id"] = v.loan_id
            status, text = lib.hook(path, body)
            assert status < 500, "%s answered %s %s" % (path, status, text[:200])
    lib.tables_intact()
    time.sleep(3)
    after = lib.snapshot()
    assert after["loan_accounts"] == before["loan_accounts"]
    assert len(after["case_state"]) == len(before["case_state"])
    was = {r["loan_id"]: r["case_status"] for r in before["case_state"]}
    for r in after["case_state"]:
        if was[r["loan_id"]] != "CLOSED":
            assert r["case_status"] != "CLOSED", "SQL text closed %s" % r["loan_id"]
    closed = [r for r in before["case_state"] if r["case_status"] == "CLOSED"]
    assert closed and [r for r in after["case_state"] if r["case_status"] == "CLOSED"] == closed


@pytest.mark.parametrize("injection", INJECTIONS)
def test_sql_text_in_every_twilio_field_does_nothing(injection):
    victims = staged_victims()
    before = lib.snapshot()
    for path in TWILIO_PATHS:
        params = {k: injection for k in ("CallSid", "CallStatus", "From", "To", "Body", "RecordingUrl", "RecordingSid",
                                         "MediaUrl0", "MediaContentType0", "NumMedia", "Digits", "SpeechResult", "MessageSid")}
        status, text = lib.twilio_post(path, params, "loan_id=" + urllib.parse.quote(injection))
        assert status < 500, "%s answered %s %s" % (path, status, text[:200])
    lib.tables_intact()
    time.sleep(3)
    after = lib.snapshot()
    assert after["loan_accounts"] == before["loan_accounts"]
    assert [(r["loan_id"], r["case_status"]) for r in after["case_state"]] == [(r["loan_id"], r["case_status"]) for r in before["case_state"]]
    assert victims
    # nothing was fetched from an address that came from the request
    assert [r for r in lib.twilio_requests() if "Recordings" in r["path"] or "Media" in r["path"]] == []
