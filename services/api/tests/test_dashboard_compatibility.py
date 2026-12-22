import json
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException

from app.repositories.activity import ActivityRepository
from app.repositories.database_status import database_status
from app.repositories.postgrest import Postgrest


@pytest.mark.parametrize("legacy", [True, False])
def test_dashboard_read(legacy):
    workspace = uuid4()
    calls = []
    metrics = {"active": 2, "statuses": {}, "priorities": {}, "amounts": {}}
    overview = {"metrics": metrics, "recent_cases": [], "activity": []}

    def handle(request):
        calls.append(request.url.path)
        assert request.headers["authorization"] == "Bearer synthetic"
        if request.method == "POST":
            assert json.loads(request.content) == {"target": str(workspace)}
            if request.url.path == "/rpc/dashboard_overview":
                if legacy:
                    return httpx.Response(404, json={"code": "PGRST202"})
                return httpx.Response(200, json=overview)
            return httpx.Response(200, json=metrics)
        assert request.url.params["workspace_id"] == f"eq.{workspace}"
        assert request.url.params["limit"] == ("5" if request.url.path == "/cases" else "6")
        return httpx.Response(200, json=[])

    with httpx.Client(
        transport=httpx.MockTransport(handle),
        base_url="https://example.invalid",
        headers={"authorization": "Bearer synthetic"},
    ) as client:
        assert ActivityRepository(Postgrest(client, uuid4()), workspace).overview() == overview
    expected = ["/rpc/dashboard_overview"]
    if legacy:
        expected.extend(["/rpc/case_metrics", "/cases", "/timeline_events"])
    assert calls == expected


@pytest.mark.parametrize("status", [401, 403, 404, 500])
def test_dashboard_does_not_bypass_failures(status):
    calls = []

    def handle(request):
        calls.append(request.url.path)
        return httpx.Response(status, json={"code": "42501", "message": "private"})

    with (
        httpx.Client(
            transport=httpx.MockTransport(handle), base_url="https://example.invalid"
        ) as client,
        pytest.raises(HTTPException) as failure,
    ):
        ActivityRepository(Postgrest(client, uuid4()), uuid4()).overview()
    assert failure.value.status_code == (status if status in (401, 403) else 503)
    assert calls == ["/rpc/dashboard_overview"]


def test_database_status_redacts_untrusted_values():
    for response in (
        httpx.Response(404, text="private"),
        httpx.Response(404, json={"code": ["private"]}),
    ):
        assert database_status(response) == {"upstream_status": 404, "database_code": "other"}
