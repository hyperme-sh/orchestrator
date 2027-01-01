"""Read-only confirmation of Conductor's already authorized host placement."""
from __future__ import annotations

import asyncio
import json
import re
from uuid import UUID

import httpx
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from hypermesh_orchestrator.config import Config, OrchestratorError, tenant_headers

FIELDS = {"operation_id", "project_id", "target", "device_id", "model_lease_id", "model_route"}
PROJECT = re.compile(r"[!-~]{1,256}")
ROUTE = re.compile(r"[!-~]{1,64}")
MAX_BYTES = 4096


def _unique(pairs: list[tuple]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def _identifier(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = UUID(value)
    except ValueError:
        return False
    return bool(parsed.int) and str(parsed) == value


async def _read(request: Request) -> dict[str, str]:
    if request.headers.get("content-type", "").partition(";")[0].strip().lower() != "application/json":
        raise HTTPException(415)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > MAX_BYTES:
            raise HTTPException(413)
        raw.extend(chunk)
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise HTTPException(400) from None
    if not isinstance(data, dict) or data.keys() != FIELDS or not all(isinstance(v, str) for v in data.values()):
        raise HTTPException(400)
    if not all(_identifier(data[key]) for key in ("operation_id", "device_id", "model_lease_id")):
        raise HTTPException(400)
    if not PROJECT.fullmatch(data["project_id"]) or not ROUTE.fullmatch(data["model_route"]):
        raise HTTPException(400)
    return data


async def _rows(client: httpx.AsyncClient, path: str, *, hosts: bool = False) -> list[dict]:
    response = await client.get(path)
    if response.status_code != 200:
        raise HTTPException(503)
    rows = response.json()
    if hosts and isinstance(rows, dict):
        rows = rows.get("hosts")
    elif hosts:
        raise HTTPException(503)
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise HTTPException(503)
    return rows


async def _confirm(client: httpx.AsyncClient, tenant: str, data: dict[str, str]) -> None:
    device, lease = data["device_id"], data["model_lease_id"]
    allowed = await _rows(client, "/api/v1/aiuditor/allowed", hosts=True)
    if not any(row.get("device_id") == device and _identifier(row.get("connection_id")) for row in allowed):
        raise HTTPException(403)
    leases = await _rows(client, "/api/v1/hypermesh/leases")
    matches = [row for row in leases if row.get("id") == lease]
    required = {
        "tenant_id": tenant, "device_id": device, "catalog_id": data["model_route"],
        "kind": "p2_loaded_model", "status": "active", "ended_at": None,
    }
    if len(matches) != 1 or not required.items() <= matches[0].items():
        raise HTTPException(403)
    tickets = await _rows(client, "/api/v1/hypermesh/renter/host-tickets", hosts=True)
    if not any(row.get("lease_id") == lease and row.get("device_id") == device
               and row.get("ticket_present") is True for row in tickets):
        raise HTTPException(403)


async def _health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


def create_app(config: Config, project: str, *, transport: httpx.AsyncBaseTransport | None = None) -> Starlette:
    if not PROJECT.fullmatch(project):
        raise OrchestratorError("--serve-placements requires a Conductor project ID")
    if not _identifier(config.tenant):
        raise OrchestratorError("--tenant must be a canonical nonzero UUID for placement")
    try:
        base = httpx.URL(config.api_base)
    except httpx.InvalidURL:
        raise OrchestratorError("Invalid placement --api-base") from None
    if base.scheme != "https" or not base.host or base.userinfo or base.query or base.fragment:
        raise OrchestratorError("Placement --api-base requires HTTPS without credentials, query or fragment")

    async def confirm(request: Request) -> JSONResponse:
        try:
            # Leave time for delivery inside Conductor's five-second client timeout.
            async with asyncio.timeout(4):
                data = await _read(request)
                if data["target"] != "hypermesh_host" or data["project_id"] != project:
                    raise HTTPException(403)
                async with httpx.AsyncClient(
                    base_url=base, headers=tenant_headers(config), transport=transport,
                    trust_env=False, follow_redirects=False,
                ) as client:
                    await _confirm(client, config.tenant, data)
        except (TimeoutError, httpx.HTTPError, ValueError, RecursionError):
            raise HTTPException(503) from None
        return JSONResponse(data, headers={"Cache-Control": "no-store"})

    return Starlette(routes=[
        Route("/v1/placements", confirm, methods=["POST"]),
        Route("/healthz", _health),
        Route("/readyz", _health),
    ])
