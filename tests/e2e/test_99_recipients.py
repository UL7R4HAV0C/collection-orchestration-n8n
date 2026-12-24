"""Done when 9: the fake Twilio saw no message or call to an unexpected number.

Collects everything every other test made the workflows send (conftest waits for n8n to go quiet first) and
checks each message against its recipient. Runs last (file name sorts after every other test)."""
import re

import pytest

import conftest
import lib


def test_no_message_went_to_an_unexpected_number():
    seen = conftest.SEEN
    if not seen:
        pytest.skip("no other test ran in this session, nothing to check")
    supervisor = lib.V["SUPERVISOR_PHONE"]
    tele = lib.V["TELE_CALLER_PHONE"]
    agents = {n for n in (lib.AGENT_DB_PHONE, lib.V.get("FIELD_AGENT_PHONE")) if n}
    wa_from = "whatsapp:" + lib.V["TWILIO_WHATSAPP_NUMBER"]
    problems = []
    for test, kind, to, frm, body, test_customers in seen:
        number = to.replace("whatsapp:", "")
        if not re.fullmatch(r"\+91\d{10}", number):
            problems.append("%s: %s to %r (not a phone number)" % (test, kind, to))
            continue
        if kind == "call":
            ok = number in test_customers
            what = "a call goes only to the customer of the case under test"
        elif body.startswith("[APPROVAL REQUIRED]"):
            ok, what = number == supervisor, "the approval request goes only to the supervisor"
        elif body.startswith("[TELE TASK]"):
            ok, what = number == tele, "the tele-caller brief goes only to the tele-caller"
        elif body.startswith("Dispatch:"):
            ok, what = number in agents, "the dispatch details go only to the field agent"
        else:
            ok = number in test_customers
            what = "a customer message goes only to the customer of the case under test"
        if not ok:
            problems.append("%s: %s to %r: %r (%s)" % (test, kind, to, body[:40], what))
        if to.startswith("whatsapp:") and frm != wa_from:
            problems.append("%s: WhatsApp from %r, expected %r" % (test, frm, wa_from))
        if not to.startswith("whatsapp:") and frm != lib.V["TWILIO_PHONE_NUMBER"]:
            problems.append("%s: %s from %r, expected the Twilio phone number" % (test, kind, frm))
    assert not problems, "\n".join(problems[:20])
