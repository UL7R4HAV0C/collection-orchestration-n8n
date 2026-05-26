import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient


@pytest.fixture
def mock_pool():
    pool = MagicMock()
    return pool


@pytest.fixture
def client(mock_pool):
    with patch("db._pool", mock_pool):
        with patch("db.get_pool", return_value=AsyncMock(return_value=mock_pool)):
            from main import app
            with TestClient(app) as c:
                yield c, mock_pool
