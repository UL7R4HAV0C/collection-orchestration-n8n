"""Staff login: scrypt passwords, sessions kept in the database, one role per person."""
import asyncio
import hashlib
import hmac
import os
import secrets
import time
from collections import defaultdict, deque
from typing import Annotated

from fastapi import Cookie, Depends, Header, HTTPException, Request
from pydantic import BaseModel

from db import get_pool

COOKIE = "collections_session"
SESSION_HOURS = 12
MAX_FAILURES, FAILURE_WINDOW = 8, 300  # wrong passwords per username, seconds

# Admins may do everything. Viewers may only look.
ROLES = ("admin", "supervisor", "tele_caller", "viewer")


class User(BaseModel):
    id: int
    username: str
    name: str
    role: str


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64 * 1024 * 1024)


def check_password(password: str, stored: str) -> bool:
    salt, expected = stored.split("$")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)).hex(), expected)


# Checked when the username does not exist, so the reply takes as long as for a real one.
_NOBODY = hash_password(secrets.token_hex(16))
_failures: dict[str, deque] = defaultdict(deque)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def sign_in(username: str, password: str) -> tuple[User, str]:
    username = username.strip().lower()
    now = time.monotonic()
    for name in [n for n, times in _failures.items() if not times or now - times[-1] > FAILURE_WINDOW]:
        del _failures[name]
    recent = _failures[username]
    while recent and now - recent[0] > FAILURE_WINDOW:
        recent.popleft()
    if len(recent) >= MAX_FAILURES:
        raise HTTPException(429, "Too many wrong passwords. Wait 5 minutes, then try again.")
    # Counted before the slow check, so parallel guesses cannot slip past the limit.
    recent.append(now)

    pool = await get_pool()
    row = await pool.fetchrow(
        "SELECT id, username, name, role, password_hash FROM staff_users WHERE username = $1 AND active", username
    )
    ok = await asyncio.to_thread(check_password, password, row["password_hash"] if row else _NOBODY)
    if not row or not ok:
        raise HTTPException(401, "The username or password is wrong.")

    _failures.pop(username, None)
    token = secrets.token_urlsafe(32)
    await pool.execute("DELETE FROM staff_sessions WHERE expires_at < now()")
    await pool.execute(
        "INSERT INTO staff_sessions (token_hash, user_id, expires_at) VALUES ($1, $2, now() + make_interval(hours => $3))",
        _token_hash(token), row["id"], SESSION_HOURS,
    )
    return User(**{k: row[k] for k in ("id", "username", "name", "role")}), token


async def sign_out(token: str) -> None:
    pool = await get_pool()
    await pool.execute("DELETE FROM staff_sessions WHERE token_hash = $1", _token_hash(token))


# Used when the login is switched off. The id 0 tells the dashboard that there is nothing to sign out of.
LOCAL_USER = User(id=0, username="local", name="Local user", role="admin")


def login_is_off(request: Request) -> bool:
    """DASHBOARD_LOGIN=off works only while the dashboard is closed to the network. The host check stops a
    website that points its own name at this computer, and tunnels such as ngrok add a forwarded header."""
    return (
        os.environ.get("DASHBOARD_LOGIN", "").strip().lower() == "off"
        and os.environ.get("DASHBOARD_BIND", "127.0.0.1") == "127.0.0.1"
        and request.url.hostname in ("localhost", "127.0.0.1")
        and not any(h in request.headers for h in ("x-forwarded-for", "x-forwarded-host", "forwarded"))
    )


async def current_user(request: Request, collections_session: Annotated[str | None, Cookie()] = None) -> User:
    if login_is_off(request):
        return LOCAL_USER
    if collections_session:
        pool = await get_pool()
        row = await pool.fetchrow(
            "SELECT u.id, u.username, u.name, u.role FROM staff_sessions s JOIN staff_users u ON u.id = s.user_id "
            "WHERE s.token_hash = $1 AND s.expires_at > now() AND u.active",
            _token_hash(collections_session),
        )
        if row:
            return User(**dict(row))
    raise HTTPException(401, "Sign in to continue.")


CurrentUser = Annotated[User, Depends(current_user)]


def allow(*roles: str):
    """Lets these roles (and admins) through and hands the action the person who is signed in."""

    async def check(user: CurrentUser) -> User:
        if user.role != "admin" and user.role not in roles:
            raise HTTPException(403, "Your role does not allow this action.")
        return user

    return Depends(check)


def from_dashboard(x_dashboard: Annotated[str | None, Header()] = None) -> None:
    """Browsers do not let other websites send this header, so a hostile page cannot start calls."""
    if not x_dashboard:
        raise HTTPException(403, "Actions can only be started from the dashboard.")


def cookie_is_secure() -> bool:
    return os.environ.get("DASHBOARD_URL", "").startswith("https://")
