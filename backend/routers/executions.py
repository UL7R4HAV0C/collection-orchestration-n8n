import asyncio
from datetime import datetime

import httpx
from fastapi import APIRouter, HTTPException

from n8n_client import get_execution_with_data, get_executions, get_workflow_name_map

router = APIRouter()

STICKY_NOTE = "n8n-nodes-base.stickyNote"


def _step(name: str, runs: list[dict] | None) -> dict:
    """A node can run many times in a loop. One failed pass makes the step failed."""
    if not runs:
        return {"name": name, "status": "not_run", "error": None}
    error = next((run["error"] for run in runs if run.get("error")), None)
    return {
        "name": name,
        "status": "error" if error else "ok",
        "error": (error.get("message") or "")[:200] if error else None,
    }


def _duration_ms(started: str | None, stopped: str | None) -> int | None:
    if not started or not stopped:
        return None
    return int((datetime.fromisoformat(stopped) - datetime.fromisoformat(started)).total_seconds() * 1000)


def parse_execution(data: dict) -> dict:
    # The run carries the workflow as it was at that moment, so renamed nodes still match.
    workflow = data.get("workflowData") or {}
    run_data = ((data.get("data") or {}).get("resultData") or {}).get("runData") or {}
    nodes = [n for n in workflow.get("nodes", []) if n.get("type") != STICKY_NOTE]
    names = [n["name"] for n in sorted(nodes, key=lambda n: n.get("position", [0, 0])[0])]
    names += [name for name in run_data if name not in names]
    return {
        "execution_id": data.get("id"),
        "workflow_name": workflow.get("name", "unknown"),
        "status": data.get("status", "unknown"),
        "started_at": data.get("startedAt"),
        "duration_ms": _duration_ms(data.get("startedAt"), data.get("stoppedAt")),
        "nodes": [_step(name, run_data.get(name)) for name in names],
    }


def _unavailable(error: httpx.HTTPError) -> HTTPException:
    print(f"[n8n] {type(error).__name__}: {error}")
    return HTTPException(502, "The automation server (n8n) did not answer. The server log has the reason.")


@router.get("/executions")
async def list_executions():
    try:
        data, names = await asyncio.gather(get_executions(limit=50), get_workflow_name_map())
    except httpx.HTTPError as e:
        raise _unavailable(e)
    return [
        {
            "id": e.get("id"),
            "workflow_name": names.get(e.get("workflowId", ""), "Deleted workflow"),
            "status": e.get("status"),
            "started_at": e.get("startedAt"),
            "stopped_at": e.get("stoppedAt"),
        }
        for e in data.get("data", [])
    ]


@router.get("/executions/{execution_id}")
async def get_execution(execution_id: int):
    try:
        return parse_execution(await get_execution_with_data(execution_id))
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise HTTPException(404, "n8n no longer keeps this run.")
        raise _unavailable(e)
    except httpx.HTTPError as e:
        raise _unavailable(e)
