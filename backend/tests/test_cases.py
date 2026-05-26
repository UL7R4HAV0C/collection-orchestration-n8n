import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient


def _make_row(overrides=None):
    base = {
        "loan_id": "LOAN-TEST-001",
        "customer_name": "Test User",
        "customer_phone": "+910000000000",
        "emi_amount": 10000,
        "case_status": "BOUNCED",
        "risk_priority": "HIGH",
        "bounce_date": None,
        "created_at": "2026-01-01T00:00:00",
        "updated_at": "2026-01-02T00:00:00",
        "days_since_bounce": None,
    }
    if overrides:
        base.update(overrides)
    return base


def _make_pool(fetch_return=None, fetchrow_return=None):
    pool = MagicMock()
    pool.fetch = AsyncMock(return_value=fetch_return or [])
    pool.fetchrow = AsyncMock(return_value=fetchrow_return)
    pool.close = AsyncMock()
    return pool


def test_list_cases_returns_list():
    pool = _make_pool(fetch_return=[dict(_make_row())])
    mock_get_pool = AsyncMock(return_value=pool)

    with patch("db.get_pool", mock_get_pool), \
         patch("routers.cases.get_pool", mock_get_pool):
        from main import app
        with TestClient(app) as client:
            resp = client.get("/api/cases")
            assert resp.status_code == 200
            data = resp.json()
            assert isinstance(data, list)
            assert data[0]["loan_id"] == "LOAN-TEST-001"
            assert data[0]["case_status"] == "BOUNCED"


def test_get_case_found():
    pool = _make_pool(fetchrow_return=dict(_make_row()))
    mock_get_pool = AsyncMock(return_value=pool)

    with patch("db.get_pool", mock_get_pool), \
         patch("routers.cases.get_pool", mock_get_pool):
        from main import app
        with TestClient(app) as client:
            resp = client.get("/api/cases/LOAN-TEST-001")
            assert resp.status_code == 200
            assert resp.json()["loan_id"] == "LOAN-TEST-001"


def test_get_case_not_found():
    pool = _make_pool(fetchrow_return=None)
    mock_get_pool = AsyncMock(return_value=pool)

    with patch("db.get_pool", mock_get_pool), \
         patch("routers.cases.get_pool", mock_get_pool):
        from main import app
        with TestClient(app) as client:
            resp = client.get("/api/cases/LOAN-MISSING")
            assert resp.status_code == 404
