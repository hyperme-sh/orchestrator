# Host placement for remote agents

[HM-022 design](https://github.com/hyperme-sh/docs/blob/main/design/orchestrator-v1-agent-routing.md#orchestrator-service-shape-v1)
and [Conductor client](https://github.com/hyperme-sh/conductor/blob/cedf638b5efaa89a1e653ad705438b38f3bd266c/internal/machineingress/placement.go).

Run the existing executable with the tenant's existing HYPERMESH_API_KEY in
the environment. For example, behind the internal HTTPS listener run

```sh
hypermesh-orchestrator --serve-placements squad --tenant "$TENANT_ID" --api-base "$API_BASE"
```

Each instance serves one tenant and project. HTTP binds to 127.0.0.1:8080
by default. Use --listen and --port for a different internal bind address.
Conductor requires an HTTPS origin. Restrict ingress to Conductor at the
private TLS boundary. The client sends no authorization header or tenant.
Never expose the listener publicly. GET /healthz and /readyz report process
and configuration readiness. Neither checks capacity.

POST /v1/placements accepts application/json up to 4096 bytes. The six
required strings are operation_id, project_id, target (hypermesh_host),
device_id, model_lease_id and model_route. IDs for the operation, device
and lease are canonical nonzero UUIDs. Project and route use printable
non-space ASCII with limits of 256 and 64 characters respectively.

Conductor checks the operation and project grant with Plane before placement
and rechecks before dispatch. Orchestrator confirms the configured project,
AIuditor allowed device, active Plane model lease for that tenant, device and
catalog route, and an issued ticket for that device and lease. Each request
reads fresh state using the configured tenant credential. Success returns
HTTP 200 with exactly the same six values. There is no alternative destination
or ticket material in the response. No lease is opened or closed. No prompts,
pricing, accounting, scheduling or decision calls are involved.

Malformed input returns 400, oversized bodies 413 and unsupported media 415.
An ineligible placement returns 403. Unavailable owner data or a four-second
deadline returns 503. Conductor rejects any non-200 reply, changed placement
or late result. Its five-second timeout is further bounded by the grant expiry.
