from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from main import app
from n8n_client import WorkflowError, _webhook_result

MANDATE = {"new_bank": "Kotak", "account_last4": "9911", "mandate_type": "UPI Autopay", "tele_caller_name": "Priya"}
HOLD = {"supervisor": "Vikram", "reason": "Customer pays online today"}
BAD = "x'; DROP TABLE a; --"


class Api:
    def __init__(self, status):
        self.row = status and {"id": 7, "case_status": status, "emi_amount": 6400, "customer_phone": "+910000000001"}
        self.workflow = AsyncMock(return_value={})
        self.conn = MagicMock(execute=AsyncMock(), fetchval=AsyncMock(return_value=7))

    def post(self, path, body=None, loan="LOAN-1", headers={"X-Dashboard": "1"}):
        pool = MagicMock(fetchrow=AsyncMock(return_value=self.row))
        pool.acquire.return_value.__aenter__ = AsyncMock(return_value=self.conn)
        pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)
        self.conn.transaction.return_value.__aenter__ = AsyncMock()
        self.conn.transaction.return_value.__aexit__ = AsyncMock(return_value=False)
        with patch("main.get_pool", AsyncMock()), \
             patch("routers.actions.get_pool", AsyncMock(return_value=pool)), \
             patch("routers.actions.call_workflow", self.workflow), TestClient(app) as client:
            return client.post(f"/api/cases/{loan}/{path}", json=body or {}, headers=headers)


@pytest.mark.parametrize("path,status,body,webhook,sent", [
    ("trigger-bounce", "PRE_DUE", {}, "nach-bounce",
     {"loan_id": "LOAN-1", "return_code": "INSUFFICIENT_FUNDS", "amount": 6400.0}),
    ("approve-field", "FIELD_PENDING", {"supervisor": "Vikram"}, "supervisor-approve",
     {"loan_id": "LOAN-1", "supervisor": "Vikram"}),
    ("record-collection", "FIELD_DISPATCHED", {}, "field-collected", {"loan_id": "LOAN-1"}),
    ("submit-emandate", "REHAB_ALLOCATED", MANDATE, "emandate-submitted",
     {"loan_id": "LOAN-1", "bank": "Kotak", "account_last4": "9911", "mandate_type": "UPI Autopay", "tele_caller": "Priya"}),
    ("trigger-next-cycle", "NEXT_CYCLE", {}, "trigger-next-cycle", {"loan_id": "LOAN-1"}),
    ("record-debit", "NEXT_CYCLE", {"cleared": True}, "nach-success",
     {"loan_id": "LOAN-1", "status": "SUCCESS", "amount": 6400.0}),
    ("record-debit", "NEXT_CYCLE", {"cleared": False}, "nach-success",
     {"loan_id": "LOAN-1", "status": "FAILED", "amount": 6400.0}),
])
def test_action_starts_its_workflow(path, status, body, webhook, sent):
    api = Api(status)
    assert api.post(path, body).status_code == 200
    api.workflow.assert_awaited_once_with(webhook, sent)


ACTIONS = [("trigger-bounce", {}), ("approve-field", {"supervisor": "V"}), ("hold-field", HOLD),
           ("record-collection", {}), ("submit-emandate", MANDATE), ("trigger-next-cycle", {}),
           ("record-debit", {"cleared": True}), ("call-customer", {})]


@pytest.mark.parametrize("path,body", ACTIONS)
def test_wrong_status_missing_case_and_unsafe_loan_change_nothing(path, body):
    for status, loan, code in [("COLLECTED", "LOAN-1", 409), (None, "LOAN-1", 404), ("PRE_DUE", "L' OR '1'='1", 422)]:
        api = Api(status)
        assert api.post(path, body, loan).status_code == code
        api.workflow.assert_not_awaited()
        api.conn.execute.assert_not_awaited()
        api.conn.fetchval.assert_not_awaited()


@pytest.mark.parametrize("path,status,body", [
    ("approve-field", "FIELD_PENDING", {"supervisor": BAD}),
    ("approve-field", "FIELD_PENDING", {}),
    ("trigger-bounce", "PRE_DUE", {"return_code": BAD}),
    ("record-debit", "NEXT_CYCLE", {}),
    *[("submit-emandate", "REHAB_ALLOCATED", {**MANDATE, field: BAD}) for field in MANDATE],
])
def test_unsafe_or_missing_values_are_refused(path, status, body):
    api = Api(status)
    assert api.post(path, body).status_code == 422
    api.workflow.assert_not_awaited()


def test_hold_keeps_the_agent_back_and_logs_why():
    api = Api("FIELD_PENDING")
    assert api.post("hold-field", HOLD).status_code == 200
    api.workflow.assert_not_awaited()
    assert "ON_HOLD" in api.conn.fetchval.await_args.args[0]
    (log,) = api.conn.execute.await_args_list
    assert log.args[1:] == ("LOAN-1", "Visit put on hold by Vikram: Customer pays online today")


@pytest.mark.parametrize("error,code", [(WorkflowError("stopped"), 502), (httpx.ReadTimeout("slow"), 504)])
def test_workflow_failure_is_reported(error, code):
    api = Api("FIELD_DISPATCHED")
    api.workflow.side_effect = error
    resp = api.post("record-collection")
    assert resp.status_code == code and resp.json()["detail"]


def test_hold_loses_to_an_approval_that_landed_first():
    api = Api("FIELD_PENDING")
    api.conn.fetchval.return_value = None
    assert api.post("hold-field", HOLD).status_code == 409
    api.conn.execute.assert_not_awaited()


@pytest.mark.parametrize("path,body", ACTIONS)
def test_other_websites_cannot_start_actions(path, body):
    api = Api("FIELD_PENDING")
    assert api.post(path, body, headers={}).status_code == 403
    api.workflow.assert_not_awaited()


@pytest.mark.parametrize("name,code", [("Maya D'Souza", 200), ("   ", 422), ("' OR 1=1", 422)])
def test_real_names_are_accepted(name, code):
    assert Api("FIELD_PENDING").post("approve-field", {"supervisor": name}).status_code == code


def test_error_status_from_n8n_is_not_success():
    req = httpx.Request("POST", "http://n8n/webhook/x")
    with pytest.raises(WorkflowError):
        _webhook_result(httpx.Response(500, request=req, text="boom"))
    with pytest.raises(WorkflowError, match="nothing was changed"):
        _webhook_result(httpx.Response(403, request=req))
    assert _webhook_result(httpx.Response(200, request=req)) == {}


def test_call_uses_the_mandate_script_and_hides_twilio_errors(monkeypatch):
    for name, value in {"TWILIO_ACCOUNT_SID": "sid", "TWILIO_AUTH_TOKEN": "t", "TWILIO_PHONE_NUMBER": "+1",
                        "WEBHOOK_URL": "https://x.test/"}.items():
        monkeypatch.setenv(name, value)
    req = httpx.Request("POST", "https://api.twilio.com")
    for reply, code in [(httpx.Response(201, request=req, json={"status": "queued"}), 200),
                        (httpx.Response(401, request=req, text="account sid"), 502)]:
        with patch("routers.actions.httpx.AsyncClient.post", AsyncMock(return_value=reply)) as post:
            resp = Api("REHAB_ALLOCATED").post("call-customer")
            assert resp.status_code == code and "sid" not in resp.text
            assert post.await_args.kwargs["data"]["Url"] == "https://x.test/webhook/twiml/mandate-help"
