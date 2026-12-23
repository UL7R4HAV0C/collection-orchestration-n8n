import httpx
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

from n8n_client import WorkflowError, _webhook_result


def _pool(status):
    pool = MagicMock()
    row = {"case_status": status, "emi_amount": 6400} if status else None
    pool.fetchrow = AsyncMock(return_value=row)
    conn = MagicMock(fetchrow=AsyncMock(return_value=row))
    pool.acquire.return_value.__aenter__ = AsyncMock(return_value=conn)
    pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)
    return pool


def _post(path, status, get=None, post=None, body=None):
    get, post = get or AsyncMock(return_value={}), post or AsyncMock(return_value={})
    with patch("main.get_pool", AsyncMock()), \
         patch("routers.actions.get_pool", AsyncMock(return_value=_pool(status))), \
         patch("routers.actions.call_n8n_webhook", get), \
         patch("routers.actions.post_n8n_webhook", post):
        from main import app
        with TestClient(app) as client:
            return client.post(f"/api/cases/LOAN-1/{path}", json=body or {}), get, post


def test_record_collection_calls_field_webhook():
    resp, get, _ = _post("record-collection", "FIELD_DISPATCHED")
    assert resp.status_code == 200
    get.assert_awaited_once_with("field-collected", {"loan_id": "LOAN-1"})


def test_record_debit_reports_success_to_workflow():
    resp, _, post = _post("record-debit", "NEXT_CYCLE")
    assert resp.status_code == 200
    post.assert_awaited_once_with(
        "nach-success", {"loan_id": "LOAN-1", "status": "SUCCESS", "amount": 6400.0}
    )


@pytest.mark.parametrize("path,status,code", [
    ("record-collection", "FIELD_PENDING", 400),
    ("record-collection", None, 404),
    ("record-debit", "BOUNCED", 400),
])
def test_wrong_status_never_reaches_workflow(path, status, code):
    resp, get, post = _post(path, status)
    assert resp.status_code == code
    get.assert_not_awaited()
    post.assert_not_awaited()


def test_emandate_uses_the_names_the_workflow_reads():
    body = {"new_bank": "Kotak", "account_last4": "9911", "mandate_type": "UPI Autopay", "tele_caller_name": "Priya"}
    resp, get, _ = _post("submit-emandate", "REHAB_ALLOCATED", body=body)
    assert resp.status_code == 200
    sent = get.await_args.args[1]
    assert (sent["bank"], sent["tele_caller"], sent["account_last4"]) == ("Kotak", "Priya", "9911")


MANDATE = {"new_bank": "Kotak", "account_last4": "9911", "mandate_type": "UPI Autopay", "tele_caller_name": "Priya"}
BAD = "x'; DROP TABLE a; --"


@pytest.mark.parametrize("path,status,body", [
    ("approve-field", "FIELD_PENDING", {"supervisor": BAD}),
    ("trigger-bounce", "PRE_DUE", {"return_code": BAD}),
    *[("submit-emandate", "REHAB_ALLOCATED", {**MANDATE, field: BAD}) for field in MANDATE],
])
def test_text_that_could_break_sql_never_reaches_a_workflow(path, status, body):
    resp, get, post = _post(path, status, body=body)
    assert resp.status_code == 422
    get.assert_not_awaited()
    post.assert_not_awaited()


@pytest.mark.parametrize("path,body", [
    ("approve-field", {}), ("submit-emandate", MANDATE), ("trigger-bounce", {}), ("record-collection", {}),
    ("record-debit", {}), ("trigger-next-cycle", {}), ("call-customer", {}),
])
def test_unsafe_loan_id_is_refused(path, body):
    get = AsyncMock()
    with patch("main.get_pool", AsyncMock()), patch("routers.actions.call_n8n_webhook", get):
        from main import app
        with TestClient(app) as client:
            assert client.post(f"/api/cases/L1' OR '1'='1/{path}", json=body).status_code == 422
    get.assert_not_awaited()


def test_bounce_still_routes_the_case_when_step_one_fails():
    post = AsyncMock(side_effect=[WorkflowError("stopped"), {}])
    resp, _, _ = _post("trigger-bounce", "PRE_DUE", post=post)
    assert post.await_count == 2
    assert resp.status_code == 502


def test_workflow_error_status_is_not_success():
    req = httpx.Request("GET", "http://n8n/webhook/x")
    with pytest.raises(WorkflowError):
        _webhook_result(httpx.Response(500, request=req, text="boom"))
    assert _webhook_result(httpx.Response(200, request=req)) == {}
