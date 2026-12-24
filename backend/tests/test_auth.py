"""The real sign-in, on temporary tables that hide the real ones for one connection."""
import asyncio
import os
from unittest.mock import AsyncMock, patch

import asyncpg
import httpx
import pytest

import auth
from main import app

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="needs Postgres")
HEADERS = {"X-Dashboard": "1"}
PASSWORD = "correct horse battery"


def signed_out(scenario, env=None):
    """Runs scenario(http, db) with no test user in place."""
    async def run():
        app.dependency_overrides.clear()
        auth._failures.clear()
        db = await asyncpg.connect(os.environ["DATABASE_URL"])
        try:
            await db.execute("""
                CREATE TEMP TABLE staff_users (LIKE public.staff_users INCLUDING DEFAULTS);
                CREATE TEMP TABLE staff_sessions (LIKE public.staff_sessions INCLUDING DEFAULTS);
            """)
            await db.execute("INSERT INTO staff_users (id, username, name, role, password_hash) VALUES (1, 'asha', 'Asha Rao', 'viewer', $1)",
                             auth.hash_password(PASSWORD))
            with patch("auth.get_pool", AsyncMock(return_value=db)), patch.dict(os.environ, env or {"DASHBOARD_LOGIN": "on"}):
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=HEADERS) as http:
                    await scenario(http, db)
        finally:
            await db.close()
    asyncio.run(run())


def login(http, password=PASSWORD, username="asha"):
    return http.post("/api/login", json={"username": username, "password": password})


def test_every_customer_route_needs_a_login():
    async def scenario(http, db):
        open_routes = {"/api/health", "/api/login", "/api/logout"}
        checked = 0
        for path, methods in app.openapi()["paths"].items():
            if path in open_routes:
                continue
            for method in methods:
                url = path.replace("{loan_id}", "LOAN-1").replace("{execution_id}", "1")
                assert (await http.request(method, url, json={})).status_code == 401, (method, path)
                checked += 1
        assert checked >= 13
    signed_out(scenario)


def test_sign_in_and_out():
    async def scenario(http, db):
        assert (await login(http, "wrong")).status_code == 401
        assert (await login(http, username="nobody")).json() == (await login(http, "wrong")).json()
        reply = await login(http, username=" Asha ")
        assert reply.status_code == 200 and reply.json()["name"] == "Asha Rao" and "password" not in reply.text
        cookie = reply.headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=strict" in cookie
        token = http.cookies[auth.COOKIE]
        assert await db.fetchval("SELECT token_hash FROM staff_sessions") != token
        assert (await http.get("/api/me")).json()["role"] == "viewer"
        await http.post("/api/logout")
        # The old cookie is dead even if somebody kept a copy.
        assert (await http.get("/api/me", headers={"Cookie": f"{auth.COOKIE}={token}"})).status_code == 401
    signed_out(scenario)


@pytest.mark.parametrize("change", [
    "UPDATE staff_sessions SET expires_at = now() - interval '1 second'",
    "UPDATE staff_users SET active = false",
])
def test_expired_sessions_and_disabled_people_are_out(change):
    async def scenario(http, db):
        await login(http)
        assert (await http.get("/api/me")).status_code == 200
        await db.execute(change)
        assert (await http.get("/api/me")).status_code == 401
    signed_out(scenario)


def test_guessing_is_stopped_for_that_person_only():
    async def scenario(http, db):
        replies = [(await login(http, f"guess {n}")).status_code for n in range(auth.MAX_FAILURES + 1)]
        assert replies == [401] * auth.MAX_FAILURES + [429]
        assert (await login(http)).status_code == 429
        assert (await login(http, username="ravi")).status_code == 401
    signed_out(scenario)


def test_other_websites_cannot_sign_in():
    async def scenario(http, db):
        http.headers.pop("X-Dashboard")
        assert (await login(http)).status_code == 403
    signed_out(scenario)


@pytest.mark.parametrize("env,host,code", [
    ({"DASHBOARD_LOGIN": "off", "DASHBOARD_BIND": "127.0.0.1"}, "localhost:5173", 200),
    ({"DASHBOARD_LOGIN": "off", "DASHBOARD_BIND": "0.0.0.0"}, "localhost:5173", 401),
    ({"DASHBOARD_LOGIN": "off", "DASHBOARD_BIND": "127.0.0.1"}, "evil.test:8010", 401),
    ({"DASHBOARD_LOGIN": "on", "DASHBOARD_BIND": "127.0.0.1"}, "localhost:5173", 401),
    ({"DASHBOARD_LOGIN": "", "DASHBOARD_BIND": "127.0.0.1"}, "localhost:5173", 401),
])
def test_login_can_only_be_off_on_this_computer(env, host, code):
    async def scenario(http, db):
        assert (await http.get("/api/me", headers={"Host": host})).status_code == code
    signed_out(scenario, env)


def test_login_stays_on_through_a_tunnel():
    async def scenario(http, db):
        headers = {"Host": "localhost:5173", "X-Forwarded-For": "203.0.113.5"}
        assert (await http.get("/api/me", headers=headers)).status_code == 401
    signed_out(scenario, {"DASHBOARD_LOGIN": "off", "DASHBOARD_BIND": "127.0.0.1"})
