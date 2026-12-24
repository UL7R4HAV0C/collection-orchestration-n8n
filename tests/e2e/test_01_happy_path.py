"""Done when 1: PRE_DUE to CLOSED with only the backend contract and signed Twilio callbacks."""
import re

import lib

KINDS = {"sms", "whatsapp", "call", "payment_link", "payment", "field", "analysis", "mandate", "debit"}


def test_bounced_case_travels_from_pre_due_to_closed():
    c = lib.make_case("PRE_DUE", emi_due_date="2026-12-15", emi_amount=12400)
    lib.fake_config(call_outcome="completed", voice_reason="INSUFFICIENT_FUNDS")
    sid = lib.V["TWILIO_ACCOUNT_SID"]

    # 1. the backend reports the bounce (one call)
    status, text = lib.hook("nach-bounce", {"loan_id": c.loan_id, "return_code": "R01"})
    assert 200 <= status < 300, (status, text)
    lib.wait_for(lambda: c.row()["payment_link_url"], 30, "the payment link to be saved on the case")
    row = c.row()
    assert row["nach_return_code"] == "R01" and row["bounce_date"]
    links = lib.razorpay_links()
    assert len(links) == 1 and links[0]["amount"] == 1240000, links
    assert row["payment_link_id"] == links[0]["id"] and row["payment_link_url"] == links[0]["short_url"]
    sms = [m for m in lib.messages(to=c.phone) if links[0]["short_url"] in lib.body_of(m)]
    assert sms, "the customer did not get the payment link by SMS"
    assert sms[0]["form"]["From"] == lib.V["TWILIO_PHONE_NUMBER"]

    # 2. nobody pays: after the wait window the orchestrator places the voice call
    lib.wait_for(lambda: lib.calls(to=c.phone), lib.PAYMENT_WAIT + 40, "the voice call")
    call = lib.calls(to=c.phone)[0]
    assert call["form"]["From"] == lib.V["TWILIO_PHONE_NUMBER"]
    assert call["form"].get("StatusCallback"), "the call asks for no status callback"

    # 3. the fake plays Twilio: fetches the TwiML, sends the recording, the final call status
    lib.wait_status(c, ("REASON_DISCOVERED",), 90)
    row = c.row()
    assert row["reason_code"] == "INSUFFICIENT_FUNDS"
    assert lib.fake_requests("api.twilio.com", "/Recordings/"), "the recording was never downloaded"
    assert lib.fake_requests("api.sarvam.ai"), "no transcription request"
    assert [r for r in lib.fake_requests("ai-gateway.e2e.test") if (r["json"] or {}).get("prompt_name") == "voice_analysis"]
    bad = [cb for cb in lib.fake("GET", "/callbacks") if not 200 <= cb["status"] < 300]
    assert not bad, "n8n refused a signed Twilio callback: %s" % [(b["step"], b["status"], b["url"]) for b in bad]

    # 4. the customer sends the screenshot on WhatsApp (signed form)
    params = {"MessageSid": "MM00000000000000000000000000000001", "AccountSid": sid,
              "From": "whatsapp:" + c.phone, "To": "whatsapp:" + lib.V["TWILIO_WHATSAPP_NUMBER"], "Body": "", "NumMedia": "1",
              "MediaUrl0": "https://api.twilio.com/2010-04-01/Accounts/%s/Messages/MM1/Media/ME1" % sid,
              "MediaContentType0": "image/jpeg"}
    status, text = lib.twilio_post("whatsapp-inbound", params)
    assert 200 <= status < 300, (status, text)
    lib.wait_status(c, ("FIELD_PENDING",), 90)
    row = c.row()
    assert row["ocr_classification"] and row["ocr_bank_detected"]

    # 5. the supervisor is asked, on the supervisor's own number, with a dashboard link
    to_sup = lib.messages(to=lib.V["SUPERVISOR_PHONE"])
    assert to_sup, "no message to the supervisor"
    link = "%s/cases/%s/approve" % (lib.V["DASHBOARD_URL"], c.loan_id)
    assert any(link in lib.body_of(m) for m in to_sup), [lib.body_of(m) for m in to_sup]
    assert not [m for m in lib.messages(to=c.phone) if "/approve" in lib.body_of(m)], "supervisor link sent to the customer"

    status, text = lib.hook("supervisor-approve", {"loan_id": c.loan_id, "supervisor": "Anita Rao"})
    assert 200 <= status < 300, (status, text)
    lib.wait_status(c, ("FIELD_DISPATCHED",), 60)
    assert c.row()["supervisor_approved_by"] == "Anita Rao"
    agent_numbers = {lib.AGENT_DB_PHONE, lib.V["FIELD_AGENT_PHONE"]}
    lib.wait_for(lambda: [m for m in lib.messages() if m["form"]["To"].replace("whatsapp:", "") in agent_numbers],
                 30, "the message to the field agent")

    # 6. the agent collects
    status, text = lib.hook("field-collected", {"loan_id": c.loan_id, "amount": 12400})
    assert 200 <= status < 300, (status, text)
    lib.wait_status(c, ("REHAB_ALLOCATED",), 60)
    row = c.row()
    assert row["field_receipt_number"] and row["ai_resolution_path"] == "NACH_REREGISTER" and row["ai_case_summary"]
    lib.wait_for(lambda: lib.messages(to=lib.V["TELE_CALLER_PHONE"]), 30, "the brief to the tele-caller")

    # 7. the tele-caller submits the new mandate
    form = {"loan_id": c.loan_id, "tele_caller": "Meera Iyer", "bank": "Axis Bank", "account_last4": "9876",
            "mandate_type": "E-mandate (net banking)"}
    status, text = lib.hook("emandate-submitted", form)
    assert 200 <= status < 300, (status, text)
    lib.wait_status(c, ("NACH_REREGISTERED", "NEXT_CYCLE"), 60)     # the workflow may go on to the reminder by itself
    row = c.row()
    assert row["next_cycle_due_date"] == "2027-01-15"
    assert (row["tele_caller_name"], row["new_nach_bank"], row["new_nach_account_last4"], row["new_nach_mandate_type"]) == (
        "Meera Iyer", "Axis Bank", "9876", "E-mandate (net banking)")

    # 8. next debit: the case waits for the bank (NEXT_CYCLE), the reminder goes out when asked, then the bank result
    lib.wait_status(c, ("NEXT_CYCLE",), 60)
    status, text = lib.hook("trigger-next-cycle", {"loan_id": c.loan_id})
    assert 200 <= status < 300, (status, text)
    wa_from = "whatsapp:" + lib.V["TWILIO_WHATSAPP_NUMBER"]
    reminder = lib.wait_for(lambda: [m for m in lib.messages(to=c.phone) if m["form"]["From"] == wa_from
                                     and "will be auto-debited tomorrow" in lib.body_of(m)],
                            30, "the next debit reminder on WhatsApp")[0]
    assert "9876" in lib.body_of(reminder), "the reminder does not name the new account: %s" % lib.body_of(reminder)
    lib.wait_for(lambda: [e for e in c.events("whatsapp") if e["detail"] == "Next EMI reminder sent on WhatsApp"],
                 30, "the reminder in the case history")
    status, text = lib.hook("nach-success", {"loan_id": c.loan_id, "status": "SUCCESS"})
    assert 200 <= status < 300, (status, text)
    lib.wait_status(c, ("CLOSED",), 60)
    assert c.row()["case_closed_at"]

    # the dashboard story: events were logged, in plain words, without phone numbers, and every step worked
    events = c.events()
    kinds = {e["kind"] for e in events}
    assert kinds <= KINDS, kinds - KINDS
    assert {"payment_link", "call", "analysis", "mandate", "debit"} <= kinds, kinds
    assert kinds & {"sms", "whatsapp"}
    assert all(e["ok"] for e in events), [(e["kind"], e["detail"]) for e in events if not e["ok"]]
    for e in events:
        assert e["detail"] and not re.search(r"\+?\d[\d ]{9,}", e["detail"]), e
