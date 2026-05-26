# Collections Dashboard — Plan 1: Infrastructure + Backend

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up a FastAPI backend + Docker services that expose all data the Collections Dashboard frontend needs via a clean REST API.

**Architecture:** FastAPI with asyncpg reads from the existing PostgreSQL `case_state` table. A separate `n8n_client` module bridges the n8n execution API for workflow visualizer data. Both backend and frontend run as new Docker services added to the existing `docker-compose.yml` with volume-mounted hot reload.

**Tech Stack:** Python 3.12, FastAPI 0.115, asyncpg 0.30, httpx 0.28, uvicorn, pytest, Docker

---

## File Map

| File | Action | Purpose |
|---|---|---|
| `docker-compose.yml` | Modify | Add `backend` and `frontend` services |
| `backend/Dockerfile` | Create | Python 3.12-slim, installs deps, hot reload via volume |
| `backend/requirements.txt` | Create | All Python dependencies |
| `backend/main.py` | Create | FastAPI app, CORS, lifespan, router registration |
| `backend/db.py` | Create | asyncpg connection pool |
| `backend/n8n_client.py` | Create | httpx wrapper for n8n API + workflow node order loader |
| `backend/routers/__init__.py` | Create | Empty |
| `backend/routers/cases.py` | Create | GET /api/cases, GET /api/cases/{loan_id} |
| `backend/routers/metrics.py` | Create | GET /api/metrics |
| `backend/routers/activity.py` | Create | GET /api/activity |
| `backend/routers/execution.py` | Create | GET /api/cases/{loan_id}/execution |
| `backend/routers/executions_list.py` | Create | GET /api/executions, GET /api/executions/{id} |
| `backend/routers/actions.py` | Create | POST approve-field, POST submit-emandate |
| `backend/tests/__init__.py` | Create | Empty |
| `backend/tests/conftest.py` | Create | TestClient fixture |
| `backend/tests/test_cases.py` | Create | Tests for cases router |
| `backend/tests/test_metrics.py` | Create | Tests for metrics router |
| `backend/tests/test_actions.py` | Create | Tests for actions router |
| `frontend/Dockerfile` | Create | Node 20-alpine, installs deps, Vite dev server |
| `frontend/package.json` | Create | React 18, Vite, Tailwind, React Router |

---

## Task 1: Backend Dockerfile + requirements.txt

**Files:**
- Create: `backend/Dockerfile`
- Create: `backend/requirements.txt`

- [ ] **Step 1: Create `backend/requirements.txt`**

```
fastapi==0.115.5
uvicorn[standard]==0.32.1
asyncpg==0.30.0
httpx==0.28.1
python-dotenv==1.0.1
pytest==8.3.4
pytest-asyncio==0.24.0
```

- [ ] **Step 2: Create `backend/Dockerfile`**

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Source is volume-mounted for hot reload — not copied here
EXPOSE 8000
CMD ["uvicorn", "main:app", "--reload", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 3: Commit**

```bash
git add backend/Dockerfile backend/requirements.txt
git commit -m "feat: add backend Dockerfile and requirements"
```

---

## Task 2: Frontend Dockerfile + package.json

**Files:**
- Create: `frontend/Dockerfile`
- Create: `frontend/package.json`
- Create: `frontend/.env`

- [ ] **Step 1: Create `frontend/Dockerfile`**

```dockerfile
FROM node:20-alpine
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm install
# Source is volume-mounted for hot reload — not copied here
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
```

- [ ] **Step 2: Create `frontend/package.json`**

```json
{
  "name": "collections-dashboard",
  "version": "0.1.0",
  "private": true,
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "react-router-dom": "^6.28.0"
  },
  "devDependencies": {
    "@types/react": "^18.3.12",
    "@types/react-dom": "^18.3.1",
    "@vitejs/plugin-react": "^4.3.3",
    "autoprefixer": "^10.4.20",
    "postcss": "^8.4.49",
    "tailwindcss": "^3.4.15",
    "typescript": "^5.6.3",
    "vite": "^5.4.11"
  }
}
```

- [ ] **Step 3: Create `frontend/.env`**

```
VITE_API_URL=http://localhost:8000
```

- [ ] **Step 4: Commit**

```bash
git add frontend/Dockerfile frontend/package.json frontend/.env
git commit -m "feat: add frontend Dockerfile and package.json"
```

---

## Task 3: Update docker-compose.yml

**Files:**
- Modify: `docker-compose.yml`

- [ ] **Step 1: Add backend and frontend services to `docker-compose.yml`**

Add these two services before the `volumes:` block at the bottom:

```yaml
  backend:
    build: ./backend
    ports:
      - "8000:8000"
    volumes:
      - ./backend:/app
      - ./n8n/workflows:/workflows:ro
    environment:
      DATABASE_URL: postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@postgres:5432/n8n
      N8N_BASE_URL: http://n8n:5678
      N8N_API_KEY: ${N8N_API_KEY}
      WORKFLOWS_DIR: /workflows
    depends_on:
      postgres:
        condition: service_healthy

  frontend:
    build: ./frontend
    ports:
      - "5173:5173"
    volumes:
      - ./frontend:/app
      - /app/node_modules
    depends_on:
      - backend
```

- [ ] **Step 2: Verify .env has N8N_API_KEY**

```bash
grep N8N_API_KEY .env
```

Expected: a line like `N8N_API_KEY=eyJhbGciOiJIUzI1NiIs...`

If missing, find it:
```bash
grep N8N_API_KEY ./.env
```

- [ ] **Step 3: Commit**

```bash
git add docker-compose.yml
git commit -m "feat: add backend and frontend Docker services to compose"
```

---

## Task 4: Database + n8n client modules

**Files:**
- Create: `backend/db.py`
- Create: `backend/n8n_client.py`

- [ ] **Step 1: Create `backend/db.py`**

```python
import asyncpg
import os
from typing import Optional

_pool: Optional[asyncpg.Pool] = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            os.environ["DATABASE_URL"], min_size=2, max_size=10
        )
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool:
        await _pool.close()
        _pool = None
```

- [ ] **Step 2: Create `backend/n8n_client.py`**

```python
import httpx
import json
import os
from pathlib import Path

N8N_BASE_URL = os.environ.get("N8N_BASE_URL", "http://n8n:5678")
N8N_API_KEY = os.environ.get("N8N_API_KEY", "")
WORKFLOWS_DIR = Path(os.environ.get("WORKFLOWS_DIR", "/workflows"))

# workflow_name -> node names sorted by x-position (left-to-right display order)
_node_orders: dict[str, list[str]] = {}


def _load_node_orders() -> None:
    if not WORKFLOWS_DIR.exists():
        return
    for f in WORKFLOWS_DIR.glob("*.json"):
        try:
            wf = json.loads(f.read_text())
            name = wf.get("name", "")
            if not name:
                continue
            nodes = wf.get("nodes", [])
            nodes_sorted = sorted(
                nodes, key=lambda n: n.get("position", [0, 0])[0]
            )
            _node_orders[name] = [n["name"] for n in nodes_sorted]
        except Exception:
            pass


_load_node_orders()


def get_node_order(workflow_name: str) -> list[str]:
    return _node_orders.get(workflow_name, [])


async def get_executions(limit: int = 50) -> dict:
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(
            f"{N8N_BASE_URL}/api/v1/executions",
            headers={"X-N8N-API-KEY": N8N_API_KEY},
            params={"limit": limit},
        )
        r.raise_for_status()
        return r.json()


async def get_execution_with_data(execution_id: int) -> dict:
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(
            f"{N8N_BASE_URL}/api/v1/executions/{execution_id}",
            headers={"X-N8N-API-KEY": N8N_API_KEY},
            params={"includeData": "true"},
        )
        r.raise_for_status()
        return r.json()


async def call_n8n_webhook(path: str, params: dict) -> dict:
    """Call an n8n webhook with GET + query params. Returns parsed JSON."""
    async with httpx.AsyncClient(timeout=15.0) as client:
        r = await client.get(
            f"{N8N_BASE_URL}/webhook/{path}",
            params=params,
        )
        return r.json()
```

- [ ] **Step 3: Commit**

```bash
git add backend/db.py backend/n8n_client.py
git commit -m "feat: add db pool and n8n client modules"
```

---

## Task 5: FastAPI app entrypoint + routers skeleton

**Files:**
- Create: `backend/main.py`
- Create: `backend/routers/__init__.py`

- [ ] **Step 1: Create `backend/routers/__init__.py`**

```python
```
(empty file)

- [ ] **Step 2: Create `backend/main.py`**

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db import get_pool, close_pool
from routers import cases, metrics, activity, execution, executions_list, actions


@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_pool()
    yield
    await close_pool()


app = FastAPI(title="Collections Dashboard API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(cases.router, prefix="/api")
app.include_router(metrics.router, prefix="/api")
app.include_router(activity.router, prefix="/api")
app.include_router(execution.router, prefix="/api")
app.include_router(executions_list.router, prefix="/api")
app.include_router(actions.router, prefix="/api")


@app.get("/api/health")
async def health():
    return {"status": "ok"}
```

- [ ] **Step 3: Commit**

```bash
git add backend/main.py backend/routers/__init__.py
git commit -m "feat: add FastAPI app entrypoint"
```

---

## Task 6: Cases router + tests

**Files:**
- Create: `backend/routers/cases.py`
- Create: `backend/tests/__init__.py`
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_cases.py`

- [ ] **Step 1: Create `backend/routers/cases.py`**

```python
from fastapi import APIRouter, HTTPException
from db import get_pool

router = APIRouter()

_SUMMARY_COLS = """
    loan_id, customer_name, customer_phone, emi_amount,
    case_status, risk_priority, bounce_date, created_at, updated_at,
    CASE
        WHEN bounce_date IS NOT NULL
        THEN (CURRENT_DATE - bounce_date::date)
        ELSE NULL
    END AS days_since_bounce
"""


@router.get("/cases")
async def list_cases():
    pool = await get_pool()
    rows = await pool.fetch(
        f"SELECT {_SUMMARY_COLS} FROM case_state ORDER BY updated_at DESC"
    )
    return [dict(r) for r in rows]


@router.get("/cases/{loan_id}")
async def get_case(loan_id: str):
    pool = await get_pool()
    row = await pool.fetchrow(
        "SELECT * FROM case_state WHERE loan_id = $1", loan_id
    )
    if not row:
        raise HTTPException(status_code=404, detail="Case not found")
    return dict(row)
```

- [ ] **Step 2: Create `backend/tests/__init__.py`**

```python
```
(empty file)

- [ ] **Step 3: Create `backend/tests/conftest.py`**

```python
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
```

- [ ] **Step 4: Write failing test — `backend/tests/test_cases.py`**

```python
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


def test_list_cases_returns_list():
    mock_row = MagicMock()
    mock_row.__iter__ = MagicMock(return_value=iter(_make_row().items()))
    mock_row.keys = MagicMock(return_value=_make_row().keys())

    pool = MagicMock()
    pool.fetch = AsyncMock(return_value=[dict(_make_row())])

    with patch("routers.cases.get_pool", AsyncMock(return_value=pool)):
        from main import app
        with TestClient(app) as client:
            resp = client.get("/api/cases")
            assert resp.status_code == 200
            data = resp.json()
            assert isinstance(data, list)
            assert data[0]["loan_id"] == "LOAN-TEST-001"
            assert data[0]["case_status"] == "BOUNCED"


def test_get_case_found():
    pool = MagicMock()
    pool.fetchrow = AsyncMock(return_value=dict(_make_row()))

    with patch("routers.cases.get_pool", AsyncMock(return_value=pool)):
        from main import app
        with TestClient(app) as client:
            resp = client.get("/api/cases/LOAN-TEST-001")
            assert resp.status_code == 200
            assert resp.json()["loan_id"] == "LOAN-TEST-001"


def test_get_case_not_found():
    pool = MagicMock()
    pool.fetchrow = AsyncMock(return_value=None)

    with patch("routers.cases.get_pool", AsyncMock(return_value=pool)):
        from main import app
        with TestClient(app) as client:
            resp = client.get("/api/cases/LOAN-MISSING")
            assert resp.status_code == 404
```

- [ ] **Step 5: Run tests — expected FAIL (module not yet importable from container)**

```bash
# WSL — from repo root
cd .
docker compose run --rm backend pytest tests/test_cases.py -v 2>&1 | tail -20
```

Expected: tests run and pass (they mock the DB so no real connection needed). If `ModuleNotFoundError`: the container isn't built yet — run `docker compose build backend` first.

- [ ] **Step 6: Build and run**

```bash
# Git Bash
docker compose build backend
docker compose run --rm backend pytest tests/test_cases.py -v
```

Expected output:
```
tests/test_cases.py::test_list_cases_returns_list PASSED
tests/test_cases.py::test_get_case_found PASSED
tests/test_cases.py::test_get_case_not_found PASSED
3 passed
```

- [ ] **Step 7: Commit**

```bash
git add backend/routers/cases.py backend/tests/__init__.py backend/tests/conftest.py backend/tests/test_cases.py
git commit -m "feat: add cases router with tests"
```

---

## Task 7: Metrics + Activity routers

**Files:**
- Create: `backend/routers/metrics.py`
- Create: `backend/routers/activity.py`
- Create: `backend/tests/test_metrics.py`

- [ ] **Step 1: Create `backend/routers/metrics.py`**

```python
from fastapi import APIRouter
from db import get_pool

router = APIRouter()


@router.get("/metrics")
async def get_metrics():
    pool = await get_pool()

    total = await pool.fetchval("SELECT COUNT(*) FROM case_state")

    by_status_rows = await pool.fetch(
        "SELECT case_status, COUNT(*) AS count FROM case_state GROUP BY case_status"
    )

    high_risk = await pool.fetchval(
        "SELECT COUNT(*) FROM case_state WHERE risk_priority = 'HIGH'"
    )

    closed_this_week = await pool.fetchval(
        """SELECT COUNT(*) FROM case_state
           WHERE case_status = 'CLOSED'
           AND case_closed_at >= NOW() - INTERVAL '7 days'"""
    )

    return {
        "total": total,
        "by_status": {r["case_status"]: r["count"] for r in by_status_rows},
        "high_risk": high_risk,
        "closed_this_week": closed_this_week,
    }
```

- [ ] **Step 2: Create `backend/routers/activity.py`**

```python
from fastapi import APIRouter
from db import get_pool

router = APIRouter()


def _derive_events(row: dict) -> list[dict]:
    loan_id = row["loan_id"]
    events = []

    def add(label: str, ts):
        if ts:
            events.append({"loan_id": loan_id, "event": label, "timestamp": str(ts)})

    add("Case created", row.get("created_at"))
    add("NACH bounced", row.get("bounce_date"))
    if row.get("reason_code"):
        add("Voice call — reason discovered", row.get("bounce_date") or row.get("created_at"))
    if row.get("ocr_confidence"):
        add(f"OCR confirmed — {row.get('ocr_bank_detected', 'bank')} {int((row['ocr_confidence'] or 0) * 100)}%",
            row.get("supervisor_approved_at") or row.get("updated_at"))
    add("Supervisor approved", row.get("supervisor_approved_at"))
    if row.get("field_receipt_number"):
        add(f"Cash collected — receipt {row['field_receipt_number']}", row.get("field_collected_at") or row.get("supervisor_approved_at"))
    if row.get("ai_resolution_path"):
        add(f"AI analysis — {row['ai_resolution_path']}", row.get("case_closed_at") or row.get("updated_at"))
    if row.get("new_nach_bank"):
        add(f"E-mandate submitted — {row['new_nach_bank']} ****{row.get('new_nach_account_last4', '')}", row.get("updated_at"))
    add("Case closed", row.get("case_closed_at"))

    return events


@router.get("/activity")
async def get_activity():
    pool = await get_pool()
    rows = await pool.fetch(
        "SELECT * FROM case_state ORDER BY updated_at DESC LIMIT 100"
    )

    all_events = []
    for row in rows:
        all_events.extend(_derive_events(dict(row)))

    all_events = [e for e in all_events if e["timestamp"]]
    all_events.sort(key=lambda e: e["timestamp"], reverse=True)
    return all_events[:200]
```

- [ ] **Step 3: Create `backend/tests/test_metrics.py`**

```python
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
```

- [ ] **Step 4: Run tests**

```bash
# Git Bash
docker compose run --rm backend pytest tests/test_metrics.py -v
```

Expected:
```
tests/test_metrics.py::test_metrics_shape PASSED
1 passed
```

- [ ] **Step 5: Commit**

```bash
git add backend/routers/metrics.py backend/routers/activity.py backend/tests/test_metrics.py
git commit -m "feat: add metrics and activity routers"
```

---

## Task 8: Execution router (Workflow Visualizer data)

**Files:**
- Create: `backend/routers/execution.py`

- [ ] **Step 1: Create `backend/routers/execution.py`**

```python
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from n8n_client import get_executions, get_execution_with_data, get_node_order

router = APIRouter()


def _parse_execution(exec_data: dict) -> dict:
    wf_name = exec_data.get("workflowData", {}).get("name", "unknown")
    run_data: dict = (
        exec_data.get("data", {})
        .get("resultData", {})
        .get("runData", {})
    )
    node_order = get_node_order(wf_name)
    ran_nodes = set(run_data.keys())

    nodes = []
    seen = set()

    # First: nodes in canonical order
    for node_name in node_order:
        seen.add(node_name)
        if node_name not in ran_nodes:
            nodes.append({"name": node_name, "status": "not_run", "error": None})
            continue
        step = (run_data[node_name] or [{}])[0]
        err = step.get("error")
        nodes.append({
            "name": node_name,
            "status": "error" if err else "ok",
            "error": err.get("message", "")[:200] if err else None,
        })

    # Then: any nodes that ran but weren't in the order list
    for node_name in ran_nodes:
        if node_name in seen:
            continue
        step = (run_data[node_name] or [{}])[0]
        err = step.get("error")
        nodes.append({
            "name": node_name,
            "status": "error" if err else "ok",
            "error": err.get("message", "")[:200] if err else None,
        })

    # Duration
    started = exec_data.get("startedAt")
    stopped = exec_data.get("stoppedAt") or exec_data.get("finishedAt")
    duration_ms = None
    if started and stopped:
        try:
            s = datetime.fromisoformat(started.replace("Z", "+00:00"))
            f = datetime.fromisoformat(stopped.replace("Z", "+00:00"))
            duration_ms = int((f - s).total_seconds() * 1000)
        except Exception:
            pass

    return {
        "execution_id": exec_data.get("id"),
        "workflow_name": wf_name,
        "status": exec_data.get("status", "unknown"),
        "started_at": started,
        "duration_ms": duration_ms,
        "nodes": nodes,
    }


@router.get("/cases/{loan_id}/execution")
async def get_case_execution(loan_id: str):
    """Return the most recent n8n execution that processed this loan_id."""
    try:
        executions = await get_executions(limit=20)
        exec_list = executions.get("data", [])
        if not exec_list:
            raise HTTPException(status_code=404, detail="No executions found")

        matched = None
        for summary in exec_list:
            full = await get_execution_with_data(summary["id"])
            run_str = str(
                full.get("data", {}).get("resultData", {}).get("runData", {})
            )
            if loan_id in run_str:
                matched = full
                break

        if matched is None:
            matched = await get_execution_with_data(exec_list[0]["id"])

        return _parse_execution(matched)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"n8n API error: {e}")
```

- [ ] **Step 2: Commit**

```bash
git add backend/routers/execution.py
git commit -m "feat: add execution router for workflow visualizer"
```

---

## Task 9: Executions list router

**Files:**
- Create: `backend/routers/executions_list.py`

- [ ] **Step 1: Create `backend/routers/executions_list.py`**

```python
from fastapi import APIRouter, HTTPException
from n8n_client import get_executions, get_execution_with_data
from routers.execution import _parse_execution

router = APIRouter()


@router.get("/executions")
async def list_executions():
    try:
        data = await get_executions(limit=50)
        return [
            {
                "id": e.get("id"),
                "workflow_name": (e.get("workflowData") or {}).get("name", "?"),
                "status": e.get("status"),
                "started_at": e.get("startedAt"),
                "stopped_at": e.get("stoppedAt"),
            }
            for e in data.get("data", [])
        ]
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/executions/{execution_id}")
async def get_execution_detail(execution_id: int):
    try:
        exec_data = await get_execution_with_data(execution_id)
        return _parse_execution(exec_data)
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))
```

- [ ] **Step 2: Commit**

```bash
git add backend/routers/executions_list.py
git commit -m "feat: add executions list router"
```

---

## Task 10: Actions router + tests

**Files:**
- Create: `backend/routers/actions.py`
- Create: `backend/tests/test_actions.py`

- [ ] **Step 1: Create `backend/routers/actions.py`**

```python
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from n8n_client import call_n8n_webhook

router = APIRouter()


class ApproveFieldBody(BaseModel):
    supervisor: str = "Supervisor"


class SubmitEmandateBody(BaseModel):
    new_bank: str
    account_last4: str
    mandate_type: str
    tele_caller_name: str


@router.post("/cases/{loan_id}/approve-field")
async def approve_field(loan_id: str, body: ApproveFieldBody):
    try:
        result = await call_n8n_webhook(
            "supervisor-approve",
            {"loan_id": loan_id, "supervisor": body.supervisor},
        )
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/cases/{loan_id}/submit-emandate")
async def submit_emandate(loan_id: str, body: SubmitEmandateBody):
    try:
        result = await call_n8n_webhook(
            "emandate-submitted",
            {
                "loan_id": loan_id,
                "new_bank": body.new_bank,
                "account_last4": body.account_last4,
                "mandate_type": body.mandate_type,
                "tele_caller_name": body.tele_caller_name,
            },
        )
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))
```

- [ ] **Step 2: Create `backend/tests/test_actions.py`**

```python
import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient


def test_approve_field_calls_webhook():
    mock_result = {"loan_id": "LOAN-TEST-001"}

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
    with patch("routers.actions.call_n8n_webhook", AsyncMock(return_value={})):
        from main import app
        with TestClient(app) as client:
            resp = client.post("/api/cases/LOAN-TEST-001/approve-field", json={})
            assert resp.status_code == 200


def test_submit_emandate_calls_webhook():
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
```

- [ ] **Step 3: Run all tests**

```bash
# Git Bash
docker compose run --rm backend pytest tests/ -v
```

Expected:
```
tests/test_actions.py::test_approve_field_calls_webhook PASSED
tests/test_actions.py::test_approve_field_default_supervisor PASSED
tests/test_actions.py::test_submit_emandate_calls_webhook PASSED
tests/test_actions.py::test_submit_emandate_missing_fields PASSED
tests/test_cases.py::test_list_cases_returns_list PASSED
tests/test_cases.py::test_get_case_found PASSED
tests/test_cases.py::test_get_case_not_found PASSED
tests/test_metrics.py::test_metrics_shape PASSED
8 passed
```

- [ ] **Step 4: Commit**

```bash
git add backend/routers/actions.py backend/tests/test_actions.py
git commit -m "feat: add actions router with tests — approve-field and submit-emandate"
```

---

## Task 11: Smoke test — start backend and verify all endpoints

- [ ] **Step 1: Start the full stack**

```bash
# Git Bash
docker compose up -d postgres n8n backend
```

Wait ~10 seconds for services to be healthy.

- [ ] **Step 2: Verify health endpoint**

```bash
# Git Bash
curl -s http://localhost:8000/api/health
```

Expected: `{"status":"ok"}`

- [ ] **Step 3: Verify cases endpoint**

```bash
curl -s http://localhost:8000/api/cases | python3 -c "import sys,json; d=json.load(sys.stdin); print(len(d), 'cases'); print(d[0]['loan_id'], d[0]['case_status']) if d else print('empty')"
```

Expected: `1 cases` and `LOAN-PK-2024-001 CLOSED` (or current status)

- [ ] **Step 4: Verify metrics endpoint**

```bash
curl -s http://localhost:8000/api/metrics
```

Expected: JSON with `total`, `by_status`, `high_risk`, `closed_this_week`

- [ ] **Step 5: Verify activity endpoint**

```bash
curl -s http://localhost:8000/api/activity | python3 -c "import sys,json; d=json.load(sys.stdin); [print(e['timestamp'][:16], e['loan_id'], e['event']) for e in d[:5]]"
```

Expected: 5 most recent events printed

- [ ] **Step 6: Verify execution endpoint**

```bash
curl -s http://localhost:8000/api/cases/LOAN-PK-2024-001/execution | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['workflow_name'], d['status']); [print(' ', n['status'], n['name']) for n in d['nodes'][:5]]"
```

Expected: workflow name, status `success`, and first 5 nodes with statuses

- [ ] **Step 7: Commit**

```bash
git add .
git commit -m "feat: backend smoke test passing — all endpoints verified"
```

---

## Self-Review

**Spec coverage check:**

| Spec requirement | Task |
|---|---|
| GET /api/cases | Task 6 |
| GET /api/cases/{loan_id} | Task 6 |
| GET /api/metrics | Task 7 |
| GET /api/activity | Task 7 |
| GET /api/cases/{loan_id}/execution | Task 8 |
| GET /api/executions | Task 9 |
| GET /api/executions/{id} | Task 9 |
| POST /api/cases/{loan_id}/approve-field | Task 10 |
| POST /api/cases/{loan_id}/submit-emandate | Task 10 |
| Docker backend service with hot reload | Task 3 |
| Docker frontend service scaffold | Tasks 2, 3 |
| n8n workflow node order from JSON files | Task 4 |
| CORS for localhost:5173 | Task 5 |

All spec requirements covered. ✓
