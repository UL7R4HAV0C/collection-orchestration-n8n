from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from main import app
from routers.executions import parse_execution


def get(path, **mocks):
    with patch("main.get_pool", AsyncMock()), \
         patch.multiple("routers.executions", **mocks), TestClient(app) as client:
        return client.get(path)


def test_steps_follow_the_workflow_and_a_failed_loop_pass_is_a_failure():
    run = parse_execution({
        "id": 5, "status": "error", "startedAt": "2026-05-26T12:00:00.000Z", "stoppedAt": "2026-05-26T12:00:02.500Z",
        "workflowData": {"name": "wf", "nodes": [
            {"name": "Send", "position": [200, 0]}, {"name": "Start", "position": [0, 0]},
            {"name": "Note", "position": [0, 0], "type": "n8n-nodes-base.stickyNote"},
            {"name": "Never", "position": [300, 0]}]},
        "data": {"resultData": {"runData": {"Start": [{}], "Send": [{}, {"error": {"message": "401"}}]}}},
    })
    assert [(n["name"], n["status"], n["error"]) for n in run["nodes"]] == [
        ("Start", "ok", None), ("Send", "error", "401"), ("Never", "not_run", None)]
    assert run["duration_ms"] == 2500


def test_n8n_failures_do_not_leak_addresses():
    req = httpx.Request("GET", "http://n8n:5678/api/v1/executions/9")

    def fails(status):
        response = httpx.Response(status, request=req)
        return AsyncMock(side_effect=httpx.HTTPStatusError(f"{status} for {req.url}", request=req, response=response))

    for status, expected in [(404, 404), (401, 502)]:
        resp = get("/api/executions/9", get_execution_with_data=fails(status))
        assert resp.status_code == expected and "5678" not in resp.text
    down = AsyncMock(side_effect=httpx.ConnectError("n8n:5678 refused"))
    resp = get("/api/executions", get_executions=down, get_workflow_name_map=AsyncMock(return_value={}))
    assert resp.status_code == 502 and "5678" not in resp.text
