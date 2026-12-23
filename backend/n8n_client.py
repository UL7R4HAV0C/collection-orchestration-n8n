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
    # n8n runs side effects before it answers, so an error here can mean "partly done".
    if r.is_error:
        print(f"[n8n] webhook {r.request.url.path} answered {r.status_code}: {r.text[:500]}")
        raise WorkflowError(
            f"The workflow stopped with an error ({r.status_code}). Some steps may already have "
            "run, so check the case and its run before trying again."
        )
    return r.json() if r.content else {}


async def call_n8n_webhook(path: str, params: dict) -> dict:
    """Call an n8n webhook with GET + query params. Raises WorkflowError if it failed."""
    async with httpx.AsyncClient(timeout=15.0) as client:
        return _webhook_result(
            await client.get(f"{N8N_BASE_URL}/webhook/{path}", params=params)
        )


async def post_n8n_webhook(path: str, body: dict) -> dict:
    """Call an n8n webhook with POST + JSON body. Raises WorkflowError if it failed."""
    async with httpx.AsyncClient(timeout=15.0) as client:
        return _webhook_result(
            await client.post(f"{N8N_BASE_URL}/webhook/{path}", json=body)
        )
