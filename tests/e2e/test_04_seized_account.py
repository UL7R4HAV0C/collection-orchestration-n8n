"""Done when 4: a seized account is sent the alternate payment link."""
import lib


def test_seized_account_gets_the_alternate_link():
    c = lib.make_case("PRE_DUE", emi_amount=12400)
    lib.fake_config(call_outcome="completed", voice_reason="CUSTOMER_STATED_ACCT_SEIZED",
                    transcript="Mera account court ne seize kar liya hai.")
    status, text = lib.hook("nach-bounce", {"loan_id": c.loan_id, "return_code": "R01"})
    assert 200 <= status < 300, (status, text)

    lib.wait_for(lambda: len(lib.razorpay_links()) >= 2, lib.PAYMENT_WAIT + 90, "the alternate payment link")
    first, second = lib.razorpay_links()[:2]
    assert first["id"] != second["id"]
    lib.wait_for(lambda: [m for m in lib.messages(to=c.phone) if second["short_url"] in lib.body_of(m)], 30,
                 "the SMS with the alternate link")
    assert c.row()["reason_code"] == "CUSTOMER_STATED_ACCT_SEIZED"
    assert len(lib.razorpay_links()) == 2
