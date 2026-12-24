"""Done when 9, the case rule 6 is about: a staff number that is missing means the message is skipped and logged,
never sent to someone else.

test_agent_phone_missing_in_the_database_uses_the_environment runs in the normal pass (FIELD_AGENT_PHONE is set).
test_no_agent_number_at_all needs FIELD_AGENT_PHONE empty: run.sh starts a second stack for it (marker no_agent_env)."""
import pytest

import lib


def approve(c):
    status, text = lib.hook("supervisor-approve", {"loan_id": c.loan_id, "supervisor": "Anita Rao"})
    assert 200 <= status < 300, (status, text)
    lib.wait_status(c, ("FIELD_DISPATCHED",), 40)


def dispatch_messages():
    return [m for m in lib.messages() if lib.body_of(m).startswith("Dispatch:")]


def test_agent_phone_missing_in_the_database_uses_the_environment():
    if not lib.V.get("FIELD_AGENT_PHONE"):
        pytest.skip("FIELD_AGENT_PHONE is empty in this stack")
    lib.execute("UPDATE field_agents SET phone = NULL")
    c = lib.make_case("FIELD_PENDING", field_agent_name="Ramesh")
    approve(c)
    lib.wait_for(dispatch_messages, 40, "the dispatch details to the agent")
    sent = dispatch_messages()
    assert [m["form"]["To"].replace("whatsapp:", "") for m in sent] == [lib.V["FIELD_AGENT_PHONE"]]


@pytest.mark.no_agent_env
def test_no_agent_number_at_all():
    if lib.V.get("FIELD_AGENT_PHONE"):
        pytest.skip("this test needs a stack with FIELD_AGENT_PHONE empty (tests/e2e/run.sh noagent)")
    lib.execute("UPDATE field_agents SET phone = NULL")
    c = lib.make_case("FIELD_PENDING", field_agent_name="Ramesh")
    approve(c)
    skipped = lib.wait_for(lambda: [e for e in c.events("whatsapp") if not e["ok"] and "no phone number" in e["detail"]],
                           40, "the skipped message in the case history")
    assert "field agent" in skipped[0]["detail"]
    lib.quiesce()
    assert dispatch_messages() == [], "dispatch details were sent although the agent has no number"
    # the customer still gets the notice about the visit, on the customer's own number, and nobody else gets anything
    for m in lib.messages():
        assert m["form"]["To"].replace("whatsapp:", "") == c.phone, "message to %s: %s" % (m["form"]["To"], lib.body_of(m)[:60])
    assert c.status == "FIELD_DISPATCHED"
