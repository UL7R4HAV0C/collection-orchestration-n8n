"""Done when 3: no answer three times leads to a field recommendation."""
import time

import pytest

import lib


def test_three_unanswered_calls_lead_to_field_recommendation():
    c = lib.make_case("PRE_DUE")
    lib.fake_config(call_outcome="no-answer", call_delay=1)
    status, text = lib.hook("nach-bounce", {"loan_id": c.loan_id, "return_code": "R01"})
    assert 200 <= status < 300, (status, text)

    lib.wait_status(c, ("FIELD_PENDING",), lib.PAYMENT_WAIT + 3 * (1 + lib.CALL_RETRY) + 90)
    assert len(lib.calls(to=c.phone)) == 3, "expected exactly three calls, saw %d" % len(lib.calls(to=c.phone))
    assert c.row()["voice_call_attempts"] == 3
    assert lib.messages(to=lib.V["SUPERVISOR_PHONE"]), "the supervisor was not asked"

    time.sleep(2 * lib.CALL_RETRY + 5)      # no fourth call afterwards
    assert len(lib.calls(to=c.phone)) == 3
    assert c.status == "FIELD_PENDING"


@pytest.mark.parametrize("fake_settings, event_text", [
    ({"call_conversation": False}, "answered but no usable recording"),
    ({"sarvam_fail": True}, "could not be downloaded or transcribed"),
], ids=["answered-but-no-recording", "transcription-fails"])
def test_answered_calls_that_give_no_reason_do_not_leave_the_case_bounced(fake_settings, event_text):
    c = lib.make_case("PRE_DUE")
    lib.fake_config(call_outcome="completed", call_delay=1, **fake_settings)
    status, text = lib.hook("nach-bounce", {"loan_id": c.loan_id, "return_code": "R01"})
    assert 200 <= status < 300, (status, text)

    lib.wait_status(c, ("FIELD_PENDING",), lib.PAYMENT_WAIT + 3 * (1 + lib.CALL_RETRY) + 90)
    assert len(lib.calls(to=c.phone)) == 3, "expected exactly three calls, saw %d" % len(lib.calls(to=c.phone))
    problems = [e for e in c.events("call") if not e["ok"]]
    assert any(event_text in e["detail"] for e in problems), [(e["kind"], e["detail"], e["ok"]) for e in c.events()]
    assert any("Three discovery calls" in e["detail"] for e in problems)
    assert lib.messages(to=lib.V["SUPERVISOR_PHONE"]), "the supervisor was not asked"


def test_the_daily_run_picks_up_bounced_cases_that_used_up_their_calls():
    """Safety net for a lost wait (n8n restarted): a case still BOUNCED after three calls and a day without a change."""
    import json
    wf = json.load(open(lib.REPO + "/n8n/workflows/04_wf_voice_bot_bounce.json"))
    query = [n for n in wf["nodes"] if n["name"] == "Get Exhausted Cases"][0]["parameters"]["query"]
    stale, fresh, two_calls, moved_on = lib.make_cases([
        {"status": "BOUNCED", "voice_call_attempts": 3}, {"status": "BOUNCED", "voice_call_attempts": 3},
        {"status": "BOUNCED", "voice_call_attempts": 2}, {"status": "REASON_DISCOVERED", "voice_call_attempts": 3}])
    lib.execute("SET session_replication_role = replica; UPDATE case_state SET updated_at = now() - interval '2 days' "
                "WHERE loan_id IN (%s, %s, %s)" % (lib.lit(stale.loan_id), lib.lit(two_calls.loan_id), lib.lit(moved_on.loan_id)))
    picked = {r["loan_id"] for r in lib.query(query)}
    assert picked == {stale.loan_id}, picked
