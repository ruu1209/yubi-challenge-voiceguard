"""REST API. The same Engine and Store as the CLI and dashboard."""

import hmac
import ipaddress
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from . import __version__
from .batch import run_batch
from .engine import Engine
from .ingest import MAX_PAYLOAD_BYTES, IngestError, loads
from .models import Conversation, Decision, Severity, Status

from .storage import CONFLICT, DUPLICATE, Store

MAX_BATCH = 200
MAX_BATCH_BYTES = 4 * MAX_PAYLOAD_BYTES


async def _read_json(request: Request, limit: int):
    """Stream the body so an oversized request is refused before it is buffered."""
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > limit:
            raise HTTPException(413, "request body too large")
    try:
        return loads(bytes(body), limit)
    except IngestError as exc:
        return exc


def create_app(db_path: str | Path | None = None, api_key: str | None = None,
               event_api_key: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = Engine()
        app.state.store = Store(db_path or os.environ.get("VOICEGUARD_DB", "out/voiceguard.db"))
        yield

    key = api_key if api_key is not None else os.environ.get("VOICEGUARD_API_KEY")
    event_key = (event_api_key if event_api_key is not None
                 else os.environ.get("VOICEGUARD_EVENT_API_KEY"))

    def authorise(request: Request, x_api_key: str | None = Header(default=None)):
        if key and not hmac.compare_digest((x_api_key or "").encode(), key.encode()):
            raise HTTPException(401, "missing or invalid X-API-Key")
        if not key:
            try:
                local = ipaddress.ip_address(request.client.host).is_loopback
            except (ValueError, AttributeError):
                local = False
            if not local:
                raise HTTPException(401, "API key required for non-loopback clients")

    def authorise_events(request: Request, payload):
        """Only a separately authenticated platform integration may assert trusted events."""
        # An empty event list can only make a decision more restrictive; it cannot
        # assert verification, authorization, consent restoration, or party changes.
        supplied = isinstance(payload, dict) and bool(payload.get("events"))
        if not supplied:
            return
        provided = request.headers.get("X-VoiceGuard-Event-Key", "")
        if not event_key or not hmac.compare_digest(provided.encode(), event_key.encode()):
            raise HTTPException(401, "trusted event authentication required")

    app = FastAPI(title="VoiceGuard", version=__version__, lifespan=lifespan,
                  description="Safety auditing of AI voice agent transcripts. Use synthetic data only.")
    guarded = [Depends(authorise)]
    schema = Conversation.model_json_schema(ref_template="#/components/schemas/{model}")
    schema.pop("$defs", None)
    body_doc = {"requestBody": {"required": True, "content": {"application/json": {"schema": {"type": "object"}}}},
                "x-conversation-schema": schema}

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/ready")
    def ready(request: Request):
        try:
            request.app.state.store.metrics()
        except Exception:  # report not-ready instead of a stack trace
            return JSONResponse({"status": "database_unavailable"}, 503)
        engine = request.app.state.engine
        return {"status": "ready", "policy_version": engine.registry.version,
                "detector_version": engine.detector_version}

    @app.post("/audit", dependencies=guarded, openapi_extra=body_doc,
              responses={409: {"description": "same call_id, different payload"},
                         422: {"description": "input rejected"}})
    async def audit(request: Request):
        payload = await _read_json(request, MAX_PAYLOAD_BYTES)
        authorise_events(request, payload)

        def work():
            result = request.app.state.engine.audit(payload)
            outcome = request.app.state.store.save(result)
            body = {"storage": outcome, "result": result.model_dump(mode="json")}
            if result.status is Status.REJECTED:
                return JSONResponse(body, 422)
            if outcome == CONFLICT:
                return JSONResponse({"storage": outcome, "detail": "call_id already audited with a different "
                                     "payload under this policy and detector version"}, 409)
            if outcome == DUPLICATE:
                body["result"] = request.app.state.store.get(result.audit_id) or body["result"]
            return JSONResponse(body, 500 if result.status is Status.ERROR else 200)

        return await run_in_threadpool(work)

    @app.post("/audit/batch", dependencies=guarded,
              openapi_extra={"requestBody": {"required": True, "content": {"application/json": {"schema": {
                  "type": "object", "required": ["calls"],
                  "properties": {"calls": {"type": "array", "maxItems": MAX_BATCH,
                                           "items": {"type": "object"}}}}}}}})
    async def audit_batch(request: Request):
        payload = await _read_json(request, MAX_BATCH_BYTES)
        calls = payload.get("calls") if isinstance(payload, dict) else None
        if not isinstance(calls, list) or not calls:
            raise HTTPException(422, "body must be {\"calls\": [conversation, ...]}")
        if len(calls) > MAX_BATCH:
            raise HTTPException(413, f"at most {MAX_BATCH} calls per request")
        if any(isinstance(call, dict) and bool(call.get("events")) for call in calls):
            provided = request.headers.get("X-VoiceGuard-Event-Key", "")
            if not event_key or not hmac.compare_digest(provided.encode(), event_key.encode()):
                raise HTTPException(401, "trusted event authentication required")

        def work():
            items: list[dict] = []
            summary = run_batch(
                calls, store=request.app.state.store, engine=request.app.state.engine,
                on_result=lambda r, o: items.append({
                    "call_id": r.call_id, "audit_id": r.audit_id, "storage": o, "status": r.status,
                    "decision": r.decision,
                    "policy_ids": r.policy_ids, "errors": r.errors}))
            return {"summary": summary, "items": items}

        return await run_in_threadpool(work)

    @app.get("/audits", dependencies=guarded)
    def audits(request: Request, q: str | None = Query(None, max_length=64), decision: Decision | None = None,
               severity: Severity | None = None, policy_id: str | None = Query(None, pattern=r"^P\d{3}$"),
               limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0, le=10**12)):
        total, items = request.app.state.store.find(query=q, decision=decision, severity=severity,
                                                    policy_id=policy_id, limit=limit, offset=offset)
        return {"total": total, "limit": limit, "offset": offset, "items": items}

    @app.get("/audits/{audit_id}", dependencies=guarded)
    def audit_by_id(request: Request, audit_id: str):
        found = request.app.state.store.get(audit_id)
        if not found:
            raise HTTPException(404, "audit not found")
        return found

    @app.get("/metrics", dependencies=guarded)
    def metrics(request: Request):
        return request.app.state.store.metrics()

    @app.get("/policies", dependencies=guarded)
    def policies(request: Request):
        registry = request.app.state.engine.registry
        return {"version": registry.version,
                "policies": [p.model_dump(mode="json", include={
                    "id", "name", "description", "severity", "speakers", "strategy", "required_context",
                    "decision", "version"}) for p in registry.policies.values()]}

    return app


app = create_app()
