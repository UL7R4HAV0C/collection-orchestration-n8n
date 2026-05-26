import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient


def test_metrics_shape():
    pool = MagicMock()
    pool.fetchval = AsyncMock(side_effect=[5, 2, 1])  # total, high_risk, closed_this_week
    pool.fetch = AsyncMock(return_value=[
        {"case_status": "BOUNCED", "count": 3},
        {"case_status": "CLOSED", "count": 2},
    ])

    with patch("db.get_pool", AsyncMock(return_value=pool)):
        with patch("routers.metrics.get_pool", AsyncMock(return_value=pool)):
            from main import app
            with TestClient(app) as client:
                resp = client.get("/api/metrics")
                assert resp.status_code == 200
                data = resp.json()
                assert "total" in data
                assert "by_status" in data
                assert "high_risk" in data
                assert "closed_this_week" in data
                assert data["by_status"]["BOUNCED"] == 3
