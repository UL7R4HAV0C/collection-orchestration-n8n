"""A payment link belongs to one EMI. An old payment must never settle a newer debt."""
import lib


def pay(link):
    lib.razorpay_set(link_id=link["id"], status="paid")
    status, text = lib.hook("razorpay-payment", lib.razorpay_event(link), key=None)
    assert 200 <= status < 300, (status, text)


def test_an_old_payment_does_not_settle_the_next_emi():
    c = lib.make_case("PRE_DUE", emi_due_date="2026-11-15")
    lib.hook("nach-bounce", {"loan_id": c.loan_id, "return_code": "R01"})
    lib.wait_for(lambda: c.row()["payment_link_id"], 30, "the payment link")
    link = lib.razorpay_links()[0]
    pay(link)
    lib.wait_status(c, lib.PAID, 30)
    # The first bounce's payment window must end first: when it does, it looks at the newest EMI and would call about it.
    assert lib.quiesce(), "the first payment window did not end"

    lib.execute("INSERT INTO case_state (loan_id, customer_name, customer_phone, emi_amount, emi_due_date, case_status) "
                "VALUES (%s, 'Test', %s, 12400, '2026-12-15', 'BOUNCED')" % (lib.lit(c.loan_id), lib.lit(c.phone)))
    before = len(c.events("payment"))
    pay(link)
    lib.quiesce()
    assert c.status == "BOUNCED", "an old payment settled the new EMI"
    assert len(c.events("payment")) == before


def test_paying_through_the_reminder_link_is_recorded_once():
    c = lib.make_case("NEXT_CYCLE", next_cycle_due_date="2027-01-15")
    status, text = lib.hook("trigger-next-cycle", {"loan_id": c.loan_id})
    assert 200 <= status < 300, (status, text)
    link = lib.wait_for(lib.razorpay_links, 30, "the reminder link")[0]
    pay(link)
    lib.wait_for(lambda: c.events("payment"), 30, "the payment in the history")
    pay(link)
    lib.quiesce()
    assert len(c.events("payment")) == 1
    assert c.status == "NEXT_CYCLE"
