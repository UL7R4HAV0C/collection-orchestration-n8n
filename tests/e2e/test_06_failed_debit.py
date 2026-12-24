"""Done when 6: a failed next debit does not close the case."""
import time

import lib


def test_failed_next_debit_is_not_closed():
    c = lib.make_case("NEXT_CYCLE", emi_due_date="2026-12-15", next_cycle_due_date="2027-01-15",
                      new_nach_bank="Axis Bank", new_nach_account_last4="9876", ai_resolution_path="NACH_REREGISTER")
    status, text = lib.hook("nach-success", {"loan_id": c.loan_id, "status": "FAILED"})
    assert 200 <= status < 300, (status, text)

    lib.wait_status(c, ("REHAB_ALLOCATED",), 40)
    time.sleep(3)
    row = c.row()
    assert row["case_status"] == "REHAB_ALLOCATED"
    assert row["next_cycle_nach_result"] == "FAILED"
    assert row["case_closed_at"] is None
    debit = c.events("debit")
    assert debit and not debit[-1]["ok"], debit


def test_a_second_mandate_after_a_failed_debit_is_tracked_from_scratch():
    c = lib.make_case("NEXT_CYCLE", emi_due_date="2026-12-15", next_cycle_due_date="2027-01-15",
                      new_nach_bank="Axis Bank", new_nach_account_last4="9876", ai_resolution_path="NACH_REREGISTER")
    status, text = lib.hook("nach-success", {"loan_id": c.loan_id, "status": "FAILED"})
    assert 200 <= status < 300, (status, text)
    lib.wait_status(c, ("REHAB_ALLOCATED",), 40)
    assert c.row()["next_cycle_nach_result"] == "FAILED"

    # the tele-caller registers another account
    form = {"loan_id": c.loan_id, "tele_caller": "Meera Iyer", "bank": "ICICI Bank", "account_last4": "4321",
            "mandate_type": "Physical NACH"}
    status, text = lib.hook("emandate-submitted", form)
    assert 200 <= status < 300, (status, text)
    lib.wait_status(c, ("NACH_REREGISTERED", "NEXT_CYCLE"), 40)
    row = c.row()
    assert row["next_cycle_due_date"] == "2027-02-15", "the debit date did not move past the one that failed: %s" % row["next_cycle_due_date"]
    assert row["next_cycle_nach_result"] == "PENDING", "the dashboard still shows the old failure beside the new mandate"
    assert (row["new_nach_bank"], row["new_nach_account_last4"]) == ("ICICI Bank", "4321")

    # the second debit works
    lib.wait_status(c, ("NEXT_CYCLE",), 40)
    status, text = lib.hook("nach-success", {"loan_id": c.loan_id, "status": "SUCCESS"})
    assert 200 <= status < 300, (status, text)
    lib.wait_status(c, ("CLOSED",), 40)
    row = c.row()
    assert row["next_cycle_nach_result"] == "SUCCESS" and row["case_closed_at"]
