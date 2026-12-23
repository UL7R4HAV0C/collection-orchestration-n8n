import os

import httpx

N8N_BASE_URL = os.environ.get("N8N_BASE_URL", "http://n8n:5678")
N8N_API_KEY = os.environ.get("N8N_API_KEY", "")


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


async def get_workflow_name_map() -> dict[str, str]:
    """Return {workflow_id: workflow_name} for all workflows in n8n."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(
            f"{N8N_BASE_URL}/api/v1/workflows",
            headers={"X-N8N-API-KEY": N8N_API_KEY},
            params={"limit": 100},
        )
        r.raise_for_status()
        data = r.json()
        return {w["id"]: w["name"] for w in data.get("data", [])}


class WorkflowError(Exception):
    """n8n answered a webhook with an error status."""


def _webhook_result(r: httpx.Response) -> dict:
    # n8n runs side effects before it answers, so a 5xx here can mean "partly done".
    if r.is_client_error:
        print(f"[n8n] webhook {r.request.url.path} refused with {r.status_code}: {r.text[:500]}")
        raise WorkflowError(
            f"The workflow refused this request ({r.status_code}), so nothing was changed. "
            "Refresh the case, because it may have moved on."
        )
    if r.is_error:
        print(f"[n8n] webhook {r.request.url.path} answered {r.status_code}: {r.text[:500]}")
        raise WorkflowError(
            f"The workflow stopped with an error ({r.status_code}). Some steps may already have "
            "run, so check the case and its run before trying again."
        )
    return r.json() if r.content else {}


async def call_workflow(path: str, body: dict) -> dict:
    """Start an n8n workflow. Raises WorkflowError if n8n refused or failed."""
    async with httpx.AsyncClient(timeout=15.0) as client:
        return _webhook_result(
            await client.post(
                f"{N8N_BASE_URL}/webhook/{path}",
                json=body,
                headers={"x-internal-key": os.environ.get("INTERNAL_WEBHOOK_KEY", "")},
            )
        )
