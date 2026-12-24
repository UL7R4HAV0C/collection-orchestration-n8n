import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

# every Twilio request seen over the whole run: (test, kind, to, from, body, customer numbers of that test)
SEEN = []


@pytest.fixture(scope="session", autouse=True)
def stack():
    if not lib.V:
        pytest.exit("tests/e2e/build/vars.env is missing: start the stack with tests/e2e/run.sh (or run.sh up)", 2)
    status, _ = lib.http("GET", lib.FAKE + "/__control/health", timeout=5)
    assert status == 200, "fake server is not reachable: is the stack up (tests/e2e/run.sh up)?"
    return lib


@pytest.fixture(autouse=True)
def clean(request, stack):
    if not lib.quiesce():
        print("warning: n8n still had running executions before %s" % request.node.name)
    lib.reset_db()
    lib.fake_reset()
    lib.TEST_PHONES.clear()
    yield
    if request.node.module.__name__ in ("test_00_stack", "test_13_scripts"):
        return          # these tests talk to the fake directly with made-up numbers (or not at all)
    # n8n may still be sending (the tele-caller brief after the last step, a late receipt): wait before looking
    if not lib.quiesce():
        print("warning: n8n still had running executions after %s" % request.node.name)
    try:
        for r in lib.twilio_requests():
            f = r["form"] or {}
            if r["method"] == "POST" and (r["path"].endswith("/Messages.json") or r["path"].endswith("/Calls.json")):
                SEEN.append((request.node.name, "message" if "Messages" in r["path"] else "call",
                             f.get("To", ""), f.get("From", ""), lib.body_of(r)[:80], frozenset(lib.TEST_PHONES)))
    except Exception as e:  # noqa: BLE001
        print("could not collect twilio requests: %s" % e)


@pytest.fixture
def case():
    return lib.make_case


@pytest.fixture(scope="session")
def parity():
    p = os.path.join(lib.BUILD, "parity.json")
    return json.load(open(p)) if os.path.exists(p) else {}
