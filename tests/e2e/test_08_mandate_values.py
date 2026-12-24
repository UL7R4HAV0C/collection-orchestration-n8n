"""Done when 8: the mandate form values are stored as sent."""
import pytest

import lib

FORMS = [
    {"tele_caller": "Meera Iyer", "bank": "Axis Bank", "account_last4": "9876", "mandate_type": "E-mandate (net banking)"},
    {"tele_caller": "Sean O'Brien", "bank": "State Bank of India, Main Branch", "account_last4": "0042", "mandate_type": "Physical NACH"},
    {"tele_caller": "  padded  ", "bank": "x'); DROP TABLE case_state; --", "account_last4": "1111", "mandate_type": "Debit card \"e-NACH\""},
]


@pytest.mark.parametrize("form", FORMS, ids=["plain", "quotes-and-commas", "sql-text"])
def test_mandate_form_is_stored_as_sent(form):
    c = lib.make_case("REHAB_ALLOCATED", emi_due_date="2026-12-15", ai_resolution_path="NACH_REREGISTER")
    status, text = lib.hook("emandate-submitted", dict(form, loan_id=c.loan_id))
    assert 200 <= status < 300, (status, text)
    lib.wait_status(c, ("NACH_REREGISTERED", "NEXT_CYCLE"), 40)   # may go on to the reminder by itself
    row = c.row()
    assert row["tele_caller_name"] == form["tele_caller"]
    assert row["new_nach_bank"] == form["bank"]
    assert row["new_nach_account_last4"] == form["account_last4"]
    assert row["new_nach_mandate_type"] == form["mandate_type"]
    assert row["next_cycle_due_date"] == "2027-01-15"
    lib.tables_intact()


def test_month_end_emi_date_moves_one_month():
    c = lib.make_case("REHAB_ALLOCATED", emi_due_date="2026-01-31")
    status, text = lib.hook("emandate-submitted", {"loan_id": c.loan_id, "tele_caller": "Meera Iyer", "bank": "Axis Bank",
                                                   "account_last4": "9876", "mandate_type": "Physical NACH"})
    assert 200 <= status < 300, (status, text)
    lib.wait_status(c, ("NACH_REREGISTERED", "NEXT_CYCLE"), 40)   # may go on to the reminder by itself
    assert c.row()["next_cycle_due_date"] == "2026-02-28"


@pytest.mark.parametrize("body, what", [
    ({}, "no supervisor"), ({"supervisor": ""}, "empty supervisor"), ({"supervisor": "   "}, "blank supervisor"),
    ({"supervisor": "x" * 101}, "too long a supervisor name"), ({"supervisor": 7}, "supervisor that is not text"),
], ids=["missing", "empty", "blank", "too-long", "not-text"])
def test_approval_needs_the_supervisor_name(body, what):
    c = lib.make_case("FIELD_PENDING", field_agent_name="Ramesh")
    before = lib.snapshot()
    status, text = lib.hook("supervisor-approve", dict(body, loan_id=c.loan_id))
    assert status == 400, "%s: %s %s" % (what, status, text)
    assert lib.snapshot() == before and c.status == "FIELD_PENDING"
    assert not lib.messages(), "a message was sent for a refused approval"
