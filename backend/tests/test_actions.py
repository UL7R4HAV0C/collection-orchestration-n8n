import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient


def test_approve_field_calls_webhook():
    mock_result = {"loan_id": "LOAN-TEST-001"}

    with patch("db.get_pool", AsyncMock(return_value=None)):
        with patch("routers.actions.call_n8n_webhook", AsyncMock(return_value=mock_result)):
            from main import app
            with TestClient(app) as client:
                resp = client.post(
                    "/api/cases/LOAN-TEST-001/approve-field",
                    json={"supervisor": "Vikram"},
                )
                assert resp.status_code == 200
                data = resp.json()
                assert data["success"] is True
                assert data["result"]["loan_id"] == "LOAN-TEST-001"


def test_approve_field_default_supervisor():
    with patch("db.get_pool", AsyncMock(return_value=None)):
        with patch("routers.actions.call_n8n_webhook", AsyncMock(return_value={})):
            from main import app
            with TestClient(app) as client:
                resp = client.post("/api/cases/LOAN-TEST-001/approve-field", json={})
                assert resp.status_code == 200


def test_submit_emandate_calls_webhook():
    with patch("db.get_pool", AsyncMock(return_value=None)):
        with patch("routers.actions.call_n8n_webhook", AsyncMock(return_value={"success": True})):
            from main import app
            with TestClient(app) as client:
                resp = client.post(
                    "/api/cases/LOAN-TEST-001/submit-emandate",
                    json={
                        "new_bank": "ICICI",
                        "account_last4": "4721",
                        "mandate_type": "E-mandate (net banking)",
                        "tele_caller_name": "Anjali",
                    },
                )
                assert resp.status_code == 200
                assert resp.json()["success"] is True


def test_submit_emandate_missing_fields():
    from main import app
    with TestClient(app) as client:
        resp = client.post(
            "/api/cases/LOAN-TEST-001/submit-emandate",
            json={"new_bank": "ICICI"},  # missing required fields
        )
        assert resp.status_code == 422  # FastAPI validation error
