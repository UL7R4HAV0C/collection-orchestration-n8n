from fastapi import APIRouter, HTTPException
from n8n_client import get_executions, get_execution_with_data, get_workflow_name_map
from routers.execution import _parse_execution

router = APIRouter()


@router.get("/executions")
async def list_executions():
    try:
        data, name_map = await __import__('asyncio').gather(
            get_executions(limit=50),
            get_workflow_name_map(),
        )
        return [
            {
                "id": e.get("id"),
                "workflow_name": name_map.get(e.get("workflowId", ""), "?"),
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
