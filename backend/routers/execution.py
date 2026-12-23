from datetime import datetime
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
            raise HTTPException(status_code=404, detail="No recent run mentions this case")

        return _parse_execution(matched)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"n8n API error: {e}")
