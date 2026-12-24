"""Razorpay accepts a reference of 40 characters at most (the fake enforces it); the workflows accept loan ids of
up to 64. Links must not depend on the length of the loan id, must carry a real 24 hour expiry, and a message
must not mention a payment link that does not exist."""
import time

import lib

LONG_LOAN_ID = "LOAN-" + "0" * 59          # 64 characters


def test_links_for_a_long_loan_id_are_created_and_expire_in_24_hours():
    assert len(LONG_LOAN_ID) == 64
    c = lib.make_case("PRE_DUE", loan_id=LONG_LOAN_ID, emi_amount=12400)
    lib.fake_config(call_outcome="completed", voice_reason="CUSTOMER_STATED_ACCT_SEIZED",
                    transcript="Mera account court ne seize kar liya hai.")
    status, text = lib.hook("nach-bounce", {"loan_id": c.loan_id, "return_code": "R01"})
    assert 200 <= status < 300, (status, text)

    # the bounce link, then (seized account) the alternate link
    lib.wait_for(lambda: len(lib.razorpay_links()) >= 2, lib.PAYMENT_WAIT + 90, "both payment links")
    for link in lib.razorpay_links():
        assert len(link["reference_id"]) <= 40, link["reference_id"]
        assert link["notes"]["loan_id"] == LONG_LOAN_ID
        assert abs(link["expire_by"] - (time.time() + 24 * 3600)) < 900, "the link does not expire in about 24 hours"
    first = lib.razorpay_links()[0]
    row = c.row()
    stored = lib.query("SELECT extract(epoch FROM payment_link_expiry)::bigint AS e FROM case_state WHERE loan_id = %s" % lib.lit(c.loan_id))[0]["e"]
    second = lib.razorpay_links()[1]
    # the case holds the newest link (the alternate one) and the expiry that was sent for it
    assert row["payment_link_id"] == second["id"] and stored == second["expire_by"], (row["payment_link_id"], stored, second["expire_by"])
    assert [m for m in lib.messages(to=c.phone) if first["short_url"] in lib.body_of(m)], "the customer got no bounce link"
    assert [m for m in lib.messages(to=c.phone) if second["short_url"] in lib.body_of(m)], "the customer got no alternate link"


def dispatch_notice(c):
    msgs = [m for m in lib.messages(to=c.phone) if "is on the way to collect your EMI" in lib.body_of(m)]
    return lib.body_of(msgs[0]) if msgs else None


def test_dispatch_notice_with_a_long_loan_id_carries_a_link():
    c = lib.make_case("FIELD_PENDING", loan_id=LONG_LOAN_ID, field_agent_name="Ramesh", emi_amount=12400)
    status, text = lib.hook("supervisor-approve", {"loan_id": c.loan_id, "supervisor": "Anita Rao"})
    assert 200 <= status < 300, (status, text)
    body = lib.wait_for(lambda: dispatch_notice(c), 40, "the dispatch notice to the customer")
    links = lib.razorpay_links()
    assert len(links) == 1 and len(links[0]["reference_id"]) <= 40
    assert links[0]["short_url"] in body and "pay online" in body


def test_dispatch_notice_without_a_link_does_not_mention_one():
    c = lib.make_case("FIELD_PENDING", field_agent_name="Ramesh", emi_amount=12400)
    lib.fake_config(razorpay_fail=True)
    status, text = lib.hook("supervisor-approve", {"loan_id": c.loan_id, "supervisor": "Anita Rao"})
    assert 200 <= status < 300, (status, text)
    body = lib.wait_for(lambda: dispatch_notice(c), 40, "the dispatch notice to the customer")
    assert "pay online" not in body and "unavailable" not in body and "http" not in body, body
    assert [e for e in c.events("payment_link") if not e["ok"]], "the failed link was not logged"
