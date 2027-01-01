"""Wire contract from Conductor internal/machineingress/placement.go."""
import asyncio
import json
from uuid import uuid4

import httpx
import pytest

from hypermesh_orchestrator.cli import main
from hypermesh_orchestrator.config import Config, OrchestratorError
from hypermesh_orchestrator.placement import create_app

PATH = "/v1/placements"
TENANT = str(uuid4())
CONFIG = Config("native", "https://api.example", "https://unused.example", TENANT, "fixture")
REQUEST = {
    "operation_id": str(uuid4()), "project_id": "squad", "target": "hypermesh_host",
    "device_id": str(uuid4()), "model_lease_id": str(uuid4()), "model_route": "model-v1",
}
ALLOWED = "/api/v1/aiuditor/allowed"
LEASES = "/api/v1/hypermesh/leases"
TICKETS = "/api/v1/hypermesh/renter/host-tickets"


@pytest.fixture
def owners():
    device, lease = REQUEST["device_id"], REQUEST["model_lease_id"]
    return {
        ALLOWED: {"hosts": [{"device_id": device, "connection_id": str(uuid4())}]},
        LEASES: [{"id": lease, "tenant_id": TENANT, "device_id": device, "status": "active",
                  "catalog_id": "model-v1", "ended_at": None, "kind": "p2_loaded_model"}],
        TICKETS: {"hosts": [{"device_id": device, "lease_id": lease, "ticket_present": True}]},
    }


def call(owners, *, body=REQUEST, raw=None, health=None, calls=None):
    def owner(request):
        assert request.method == "GET" and request.url.host == "api.example"
        assert request.headers["authorization"] == "Bearer fixture"
        assert request.headers["x-tenant-id"] == TENANT
        if calls is not None:
            calls.append(request.url.path)
        result = owners[request.url.path]
        if isinstance(result, Exception):
            raise result
        if isinstance(result, httpx.Response):
            return result
        return httpx.Response(200, json=result)

    async def exchange():
        app = create_app(CONFIG, "squad", transport=httpx.MockTransport(owner))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://internal") as client:
            if health:
                return await client.get(health)
            # Conductor sends only the JSON content type, no caller credentials.
            return await client.post(PATH, content=raw if raw is not None else json.dumps(body),
                                     headers={"Content-Type": "application/json"})
    return asyncio.run(exchange())


def test_conductor_contract(owners):
    calls = []
    # A different ticket for the same device cannot replace the selected one.
    owners[TICKETS]["hosts"].append(dict(owners[TICKETS]["hosts"][0], lease_id=str(uuid4())))
    response = call(owners, calls=calls)
    assert response.status_code == 200
    assert len(response.content) <= 4096
    assert response.json() == REQUEST
    assert calls == [ALLOWED, LEASES, TICKETS]
    owners[TICKETS]["hosts"].pop(0)
    assert call(owners).status_code == 403


@pytest.mark.parametrize("change", [
    {"device_id": str(uuid4())}, {"model_lease_id": str(uuid4())}, {"target": "cloud"},
    {"project_id": "other"}, {"model_route": "other"},
])
def test_no_redirect(owners, change):
    assert call(owners, body=REQUEST | change).status_code == 403


@pytest.mark.parametrize("change", [
    {"status": "starting"}, {"status": "paid"}, {"ended_at": "2026-01-01T00:00:00Z"},
    {"kind": "p1_hardware"}, {"tenant_id": str(uuid4())}, {"device_id": str(uuid4())},
])
def test_require_live_matching_model(owners, change):
    owners[LEASES][0].update(change)
    assert call(owners).status_code == 403


@pytest.mark.parametrize("change", [
    {"ticket_present": False}, {"ticket_present": 1}, {"device_id": str(uuid4())},
])
def test_ticket(owners, change):
    owners[TICKETS]["hosts"][0].update(change)
    assert call(owners).status_code == 403


@pytest.mark.parametrize("path", [ALLOWED, LEASES, TICKETS])
def test_owner_failure(owners, path):
    for failure in [httpx.ReadTimeout("fixture"), httpx.Response(302, headers={"location": "https://other"}),
                    httpx.Response(200, content=b"not json"), None]:
        owners[path] = failure
        response = call(owners)
        assert response.status_code == 503
        assert b"fixture" not in response.content


@pytest.mark.parametrize("raw", [
    b'{}', b'[]', b'{"a":1,"a":2}', b'bad', json.dumps(REQUEST | {"extra": 1}),
    json.dumps(REQUEST | {"operation_id": "0" * 36}), json.dumps(REQUEST | {"device_id": None}),
    json.dumps(REQUEST | {"model_route": "a" * 65}),
])
def test_invalid_request_before_owner_reads(raw):
    assert call({}, raw=raw).status_code == 400


def test_limits_and_health():
    assert call({}, raw=b"x" * 4097).status_code == 413
    for path in ["/healthz", "/readyz"]:
        assert call({}, health=path).status_code == 200


def test_service_entry(monkeypatch):
    seen = []
    monkeypatch.setenv("HYPERMESH_API_KEY", "fixture")
    monkeypatch.setattr("uvicorn.run", lambda app, **opts: seen.append(opts))
    assert main(["--tenant", TENANT, "--serve-placements", "squad"]) == 0
    assert seen[0]["host"] == "127.0.0.1"
    with pytest.raises(OrchestratorError, match="api-base"):
        create_app(Config("native", "http://api.example", CONFIG.chat_base, TENANT, "fixture"), "squad")
