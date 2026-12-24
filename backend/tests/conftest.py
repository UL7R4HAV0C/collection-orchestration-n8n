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


@pytest.fixture(autouse=True)
def signed_in():
    """Most tests are about something else, so an admin called Vikram is signed in. Call it to change who."""
    from auth import User, current_user
    from main import app

    def as_user(role="admin", name="Vikram"):
        app.dependency_overrides[current_user] = lambda: User(id=1, username="vikram", name=name, role=role)

    as_user()
    yield as_user
    app.dependency_overrides.clear()
