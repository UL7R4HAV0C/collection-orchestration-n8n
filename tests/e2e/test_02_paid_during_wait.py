"""Done when 2: paying online during the wait means no voice call and the case is not dragged back.
Also: an online payment on a case that was already paid in cash is flagged for staff."""
import lib


def test_online_payment_during_the_wait_stops_the_call():
    c = lib.make_case("PRE_DUE", emi_amount=12400)
    status, text = lib.hook("nach-bounce", {"loan_id": c.loan_id, "return_code": "R01"})
    assert 200 <= status < 300, (status, text)
    lib.wait_for(lambda: c.row()["payment_link_id"], 30, "the payment link")
    link = lib.razorpay_links()[0]

    # the customer pays: Razorpay's link is paid in full and the webhook arrives
    lib.razorpay_set(link_id=link["id"], status="paid")
    status, text = lib.hook("razorpay-payment", lib.razorpay_event(link), key=None)
    assert 200 <= status < 300, (status, text)
    lib.wait_status(c, lib.PAID, 30)
    assert c.events("payment"), "the payment was not logged"

    # let the whole payment window and more pass
    import time
    time.sleep(lib.PAYMENT_WAIT + 12)
    assert lib.calls() == [], "a voice call was placed after the customer paid"
    assert c.status in lib.PAID, "the case was dragged back to %s" % c.status
    assert c.row()["voice_call_attempts"] in (0, None)


def test_the_analysis_is_told_the_customer_paid_online():
    c = lib.make_case("PRE_DUE", emi_amount=12400)
    lib.hook("nach-bounce", {"loan_id": c.loan_id, "return_code": "R01"})
    lib.wait_for(lambda: c.row()["payment_link_id"], 30, "the payment link")
    lib.pay_link(lib.razorpay_links()[0])
    sent = lib.wait_for(lambda: [r for r in lib.gateway_requests("case_analysis") if (r["json"] or {}).get("payment_recovered")],
                        40, "the case analysis request")
    text = sent[0]["json"]["payment_recovered"]
    assert "paid online" in text and "RPAY-" in text and "field agent" not in text, text


def test_online_payment_after_cash_is_flagged_once():
    c = lib.make_case("FIELD_DISPATCHED", field_agent_name="Ramesh", emi_amount=12400)
    link = lib.create_link_as_client(c.loan_id)
    lib.execute("UPDATE case_state SET payment_link_id = %s WHERE loan_id = %s" % (lib.lit(link["id"]), lib.lit(c.loan_id)))

    # the agent collects cash first
    status, text = lib.hook("field-collected", {"loan_id": c.loan_id, "amount": 12400})
    assert 200 <= status < 300, (status, text)
    lib.wait_status(c, lib.PAID, 30)
    receipt = c.row()["field_receipt_number"]
    assert receipt.startswith("FLD-")
    sent = lib.wait_for(lambda: [r for r in lib.gateway_requests("case_analysis") if (r["json"] or {}).get("payment_recovered")],
                        40, "the case analysis request")
    assert "field agent collected cash" in sent[0]["json"]["payment_recovered"], sent[0]["json"]["payment_recovered"]

    # then the customer also pays the link: staff must see it, once, even when the webhook is sent again
    lib.pay_link(link)
    lib.wait_for(lambda: [e for e in c.events("payment") if "Another online payment" in e["detail"]], 30, "the warning for staff")
    lib.pay_link(link)
    lib.quiesce()
    warnings = [e for e in c.events("payment") if "Another online payment" in e["detail"]]
    assert len(warnings) == 1, warnings
    assert link["id"] in warnings[0]["detail"] and "refund" in warnings[0]["detail"]
    assert c.row()["field_receipt_number"] == receipt, "the online payment overwrote the cash receipt"
    assert c.status in lib.PAID
