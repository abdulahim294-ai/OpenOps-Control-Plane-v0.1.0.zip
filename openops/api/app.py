"""Authenticated API for AmanahOps, the governed automation execution gateway."""
import hashlib
import os
import uuid
from typing import Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.responses import FileResponse
from pathlib import Path
from urllib.parse import urlsplit
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse

from openops.domain import ActionRequest
from openops.security.auth import (
    AuthenticationError,
    AuthorizationError,
    OIDCVerifier,
    Principal,
    authorize,
)
from openops.security.redaction import redact
from openops.service import OpenOps
from openops.storage.sqlite import Store


bearer = HTTPBearer(auto_error=False)


class RequestBodyTooLarge(Exception):
    pass


class RequestBodyLimitMiddleware:
    """Enforce a streaming request-body limit, including chunked requests."""

    def __init__(self, app, max_bytes=1_048_576):
        self.app = app
        if isinstance(max_bytes, bool) or max_bytes < 1024:
            raise ValueError("request body limit must be at least 1024 bytes")
        self.max_bytes = int(max_bytes)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        declared = None
        for name, value in scope.get("headers", []):
            if name.lower() == b"content-length":
                try:
                    declared = int(value.decode("ascii"))
                except (ValueError, UnicodeDecodeError):
                    response = JSONResponse(
                        status_code=400,
                        content={"error": {"code": "INVALID_CONTENT_LENGTH", "message": "invalid content length"}},
                    )
                    await response(scope, receive, send)
                    return
                break

        if declared is not None and declared > self.max_bytes:
            response = JSONResponse(
                status_code=413,
                content={"error": {"code": "PAYLOAD_TOO_LARGE", "message": "request body too large"}},
            )
            await response(scope, receive, send)
            return

        total = 0
        response_started = False

        async def limited_receive():
            nonlocal total
            message = await receive()
            if message["type"] == "http.request":
                total += len(message.get("body", b""))
                if total > self.max_bytes:
                    raise RequestBodyTooLarge()
            return message

        async def tracked_send(message):
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except RequestBodyTooLarge:
            if response_started:
                return
            response = JSONResponse(
                status_code=413,
                content={"error": {"code": "PAYLOAD_TOO_LARGE", "message": "request body too large"}},
            )
            await response(scope, receive, send)


class RunInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str = Field(min_length=1, max_length=80, pattern=r"^[a-z][a-z0-9-]*$")
    payload: dict[str, Any] = Field(default_factory=dict)
    environment: Literal["development", "staging", "production"] = "development"
    source: str = Field(default="api", max_length=80)
    source_event_id: str | None = Field(default=None, max_length=200)
    automation: str | None = Field(default=None, max_length=200)
    parent_execution_id: str | None = Field(default=None, max_length=80)
    correlation_id: str | None = Field(default=None, max_length=80)


class DecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(default="rejected", max_length=500)


def _build_store():
    database_url = os.getenv("OPENOPS_DATABASE_URL") or os.getenv("DATABASE_URL")
    environment = os.getenv("OPENOPS_ENV", "development").lower()
    if database_url:
        from openops.storage.postgres import PostgresStore
        return PostgresStore(database_url)
    if environment == "production":
        raise RuntimeError("OPENOPS_DATABASE_URL is required in production")
    return Store(os.getenv("OPENOPS_DB", "openops.db"))


def _build_verifier():
    issuer = os.getenv("OPENOPS_OIDC_ISSUER")
    audience = os.getenv("OPENOPS_OIDC_AUDIENCE")
    jwks_url = os.getenv("OPENOPS_OIDC_JWKS_URL")
    if not (issuer and audience and jwks_url):
        return None
    return OIDCVerifier(
        issuer=issuer,
        audience=audience,
        jwks_url=jwks_url,
        roles_claim=os.getenv("OPENOPS_OIDC_ROLES_CLAIM", "roles"),
        tenant_claim=os.getenv("OPENOPS_OIDC_TENANT_CLAIM", "tenant_id"),
    )


def get_current_principal(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> Principal:
    verifier = request.app.state.verifier
    if verifier is None:
        raise HTTPException(status_code=503, detail="OIDC authentication is not configured")
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="bearer token required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return verifier.verify(credentials.credentials)
    except AuthenticationError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def require_roles(*roles: str):
    def dependency(principal: Principal = Depends(get_current_principal)) -> Principal:
        try:
            authorize(principal, roles)
            return principal
        except AuthorizationError:
            raise HTTPException(status_code=403, detail="insufficient role")
    return dependency


def _scoped_idempotency_key(tenant_id: str, supplied: str) -> str:
    material = f"{tenant_id}\0{supplied}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()


def create_app(service=None, verifier=None) -> FastAPI:
    service = service or OpenOps(_build_store())
    app = FastAPI(
        title="AmanahOps Control Plane",
        version="0.3.0",
        docs_url="/docs" if os.getenv("OPENOPS_ENABLE_DOCS", "false").lower() == "true" else None,
        redoc_url=None,
        openapi_url="/openapi.json" if os.getenv("OPENOPS_ENABLE_DOCS", "false").lower() == "true" else None,
    )
    app.state.service = service
    app.state.verifier = verifier if verifier is not None else _build_verifier()

    allowed_hosts = [
        item.strip()
        for item in os.getenv("OPENOPS_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")
        if item.strip()
    ]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)

    cors_origins = [
        item.strip()
        for item in os.getenv("OPENOPS_CORS_ORIGINS", "").split(",")
        if item.strip()
    ]
    if cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
            max_age=600,
        )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        token_url = os.getenv("OPENOPS_OIDC_TOKEN_ENDPOINT", "")
        token_parts = urlsplit(token_url)
        token_origin = (
            f"{token_parts.scheme}://{token_parts.netloc}"
            if token_parts.scheme == "https" and token_parts.netloc and not token_parts.username and not token_parts.password
            else ""
        )
        connect_sources = "'self'" + (f" {token_origin}" if token_origin else "")
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; "
            "connect-src " + connect_sources + "; img-src 'self' data:; "
            "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
        )
        response.headers["X-AmanahOps-Version"] = "0.3.0"
        return response

    app.add_middleware(
        RequestBodyLimitMiddleware,
        max_bytes=int(os.getenv("OPENOPS_MAX_BODY_BYTES", "1048576")),
    )

    @app.get("/console", include_in_schema=False)
    def console():
        required = [
            "OPENOPS_OIDC_AUTHORIZATION_ENDPOINT",
            "OPENOPS_OIDC_TOKEN_ENDPOINT",
            "OPENOPS_OIDC_CLIENT_ID",
            "OPENOPS_OIDC_REDIRECT_URI",
        ]
        if any(not os.getenv(name) for name in required):
            raise HTTPException(status_code=503, detail="OIDC console configuration is incomplete")
        console_file = Path(__file__).resolve().parent / "console" / "index.html"
        if not console_file.is_file():
            raise HTTPException(status_code=404, detail="console assets are not installed")
        return FileResponse(console_file, media_type="text/html")

    @app.get("/console/app.js", include_in_schema=False)
    def console_script():
        asset = Path(__file__).resolve().parent / "console" / "app.js"
        if not asset.is_file():
            raise HTTPException(status_code=404, detail="console script is not installed")
        return FileResponse(asset, media_type="application/javascript")

    @app.get("/console/style.css", include_in_schema=False)
    def console_styles():
        asset = Path(__file__).resolve().parent / "console" / "style.css"
        if not asset.is_file():
            raise HTTPException(status_code=404, detail="console stylesheet is not installed")
        return FileResponse(asset, media_type="text/css")

    @app.get("/auth/config", include_in_schema=False)
    def auth_config():
        values = {
            "authorization_endpoint": os.getenv("OPENOPS_OIDC_AUTHORIZATION_ENDPOINT"),
            "token_endpoint": os.getenv("OPENOPS_OIDC_TOKEN_ENDPOINT"),
            "client_id": os.getenv("OPENOPS_OIDC_CLIENT_ID"),
            "redirect_uri": os.getenv("OPENOPS_OIDC_REDIRECT_URI"),
        }
        if any(not value for value in values.values()):
            raise HTTPException(status_code=503, detail="OIDC console configuration is incomplete")
        values["scope"] = os.getenv("OPENOPS_OIDC_SCOPE", "openid profile email")
        values["audience"] = os.getenv("OPENOPS_OIDC_AUDIENCE", "")
        return values

    @app.get("/health/live", include_in_schema=False)
    def liveness():
        return {"status": "alive"}

    @app.get("/health/ready", include_in_schema=False)
    def readiness():
        try:
            service.store.healthcheck()
            return {"status": "ready"}
        except Exception:
            raise HTTPException(status_code=503, detail="storage is unavailable")

    @app.get("/health")
    def public_health():
        return {"status": "ok", "service": "amanahops-control-plane"}

    @app.get("/runs")
    def list_runs(principal: Principal = Depends(require_roles("viewer", "operator", "approver"))):
        return redact(service.store.list(principal.tenant_id))

    @app.post("/runs", status_code=201)
    def create_run(
        body: RunInput,
        principal: Principal = Depends(require_roles("operator")),
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        if not idempotency_key or len(idempotency_key) < 8 or len(idempotency_key) > 200:
            raise HTTPException(status_code=400, detail="Idempotency-Key header must contain 8-200 characters")
        request = ActionRequest(
            action=body.action,
            payload=body.payload,
            actor=principal.subject,
            environment=body.environment,
            source=body.source,
            source_event_id=body.source_event_id,
            automation=body.automation,
            parent_execution_id=body.parent_execution_id,
            correlation_id=body.correlation_id or uuid.uuid4().hex,
            idempotency_key=_scoped_idempotency_key(principal.tenant_id, idempotency_key),
            tenant_id=principal.tenant_id,
        )
        try:
            execution, _ = service.create(request)
            return redact(execution)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    @app.post("/dry-runs", status_code=201)
    def dry_run(
        body: RunInput,
        principal: Principal = Depends(require_roles("operator")),
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        if not idempotency_key or len(idempotency_key) < 8 or len(idempotency_key) > 200:
            raise HTTPException(status_code=400, detail="Idempotency-Key header must contain 8-200 characters")
        request = ActionRequest(
            action=body.action,
            payload=body.payload,
            actor=principal.subject,
            environment=body.environment,
            source=body.source,
            correlation_id=body.correlation_id or uuid.uuid4().hex,
            idempotency_key=_scoped_idempotency_key(principal.tenant_id, idempotency_key),
            tenant_id=principal.tenant_id,
        )
        try:
            execution, _ = service.create(request, dry=True)
            return redact(execution)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    @app.get("/runs/{execution_id}")
    def get_run(
        execution_id: str,
        principal: Principal = Depends(require_roles("viewer", "operator", "approver")),
    ):
        execution = service.store.get(execution_id, principal.tenant_id)
        if not execution:
            raise HTTPException(status_code=404, detail="execution not found")
        return redact(execution)

    @app.get("/runs/{execution_id}/audit")
    def get_audit(
        execution_id: str,
        principal: Principal = Depends(require_roles("viewer", "operator", "approver")),
    ):
        execution = service.store.get(execution_id, principal.tenant_id)
        if not execution:
            raise HTTPException(status_code=404, detail="execution not found")
        return redact(service.store.audits(execution_id, principal.tenant_id))

    @app.post("/runs/{execution_id}/approve")
    def approve(
        execution_id: str,
        principal: Principal = Depends(require_roles("approver")),
    ):
        try:
            return redact(service.approve(execution_id, principal.subject, principal.tenant_id))
        except KeyError:
            raise HTTPException(status_code=404, detail="execution not found")
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

    @app.post("/runs/{execution_id}/reject")
    def reject(
        execution_id: str,
        body: DecisionInput,
        principal: Principal = Depends(require_roles("approver")),
    ):
        try:
            return redact(service.reject(execution_id, principal.subject, body.reason, principal.tenant_id))
        except KeyError:
            raise HTTPException(status_code=404, detail="execution not found")
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

    @app.post("/runs/{execution_id}/cancel")
    def cancel(
        execution_id: str,
        principal: Principal = Depends(require_roles("operator", "approver")),
    ):
        try:
            return redact(service.cancel(execution_id, principal.subject, principal.tenant_id))
        except KeyError:
            raise HTTPException(status_code=404, detail="execution not found")
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

    @app.post("/runs/{execution_id}/retry")
    def retry(
        execution_id: str,
        principal: Principal = Depends(require_roles("operator")),
    ):
        try:
            return redact(service.retry(execution_id, principal.subject, principal.tenant_id))
        except KeyError:
            raise HTTPException(status_code=404, detail="execution not found")
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

    @app.post("/runs/{execution_id}/recover")
    def recover(
        execution_id: str,
        principal: Principal = Depends(require_roles("operator")),
    ):
        try:
            return redact(service.recover_stale(execution_id, principal.subject, principal.tenant_id))
        except KeyError:
            raise HTTPException(status_code=404, detail="execution not found")
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

    @app.get("/runs/{execution_id}/audit/verify")
    def verify_audit(
        execution_id: str,
        principal: Principal = Depends(require_roles("viewer", "operator", "approver")),
    ):
        execution = service.store.get(execution_id, principal.tenant_id)
        if not execution:
            raise HTTPException(status_code=404, detail="execution not found")
        verifier_method = getattr(service.store, "verify_audit_chain", None)
        if not callable(verifier_method):
            return {"verified": None, "reason": "audit-chain verification requires PostgreSQL storage"}
        return {"verified": verifier_method(execution_id, principal.tenant_id)}

    return app


app = create_app()
