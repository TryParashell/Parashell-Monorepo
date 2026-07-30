import json
import os
from contextlib import asynccontextmanager
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.request import Request as UrlRequest, urlopen

import jwt
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from favicon import register_favicon_routes
from rate_limit import build_rate_limiter
from core import (
    FeatureRequest,
    ReportError,
    ReportRequest,
    ReportResult,
    build_feature_event,
    build_issue_event,
    create_sentry_event,
    event_search_url,
    parse_sentry_dsn,
    resolve_reporter_email,
)

_CLOCK_LEEWAY_SECONDS = 10
_DEFAULT_HOSTCONTROL_URL = "https://hostcontrol.parashell.cloud/a.json"
_HOSTCONTROL_SCHEMA = 1
_HOSTCONTROL_USER_AGENT = "PS-Reception/0.1.0"
_HOSTCONTROL_DEVICE_ID_HEADER = "X-Parashell-D-ID"
_HOSTCONTROL_DEVICE_ID = "backend-reception"
_WOS_SERVICE_ID = "wos"
_DEFAULT_ENVIRONMENT = "production"
_RATE_LIMIT_MAX_REQUESTS = 10
_RATE_LIMIT_WINDOW_SECONDS = 60


def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value or not value.strip():
        raise RuntimeError("missing required environment variable: " + name)
    return value


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name, default) or "").strip()


def _split_csv(value: str | None) -> frozenset[str]:
    if not value:
        return frozenset()
    return frozenset(item.strip() for item in value.split(",") if item.strip())


def _split_tags(value: str | None) -> dict[str, str]:
    tags: dict[str, str] = {}
    if not value:
        return tags
    for item in value.split(","):
        entry = item.strip()
        if not entry or "=" not in entry:
            continue
        key, _, tag_value = entry.partition("=")
        key = key.strip()
        tag_value = tag_value.strip()
        if key and tag_value:
            tags[key] = tag_value
    return tags


@lru_cache(maxsize=1)
def _hostcontrol_document() -> dict:
    document_url = _env("HOSTCONTROL_URL") or _DEFAULT_HOSTCONTROL_URL
    request = UrlRequest(
        document_url,
        headers={
            "Accept": "application/json",
            "User-Agent": _HOSTCONTROL_USER_AGENT,
            _HOSTCONTROL_DEVICE_ID_HEADER: _HOSTCONTROL_DEVICE_ID,
        },
        method="GET",
    )
    try:
        with urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, OSError, ValueError) as exc:
        raise RuntimeError("HostControl is unavailable") from exc

    if not isinstance(payload, dict) or payload.get("schema") != _HOSTCONTROL_SCHEMA:
        raise RuntimeError("HostControl returned an unexpected schema")
    return payload


def _hostcontrol_extra(service_id: str, key: str) -> str:
    services = _hostcontrol_document().get("services")
    if not isinstance(services, dict):
        raise RuntimeError("HostControl document is missing services")
    service = services.get(service_id)
    if not isinstance(service, dict):
        raise RuntimeError("HostControl has no service " + service_id)
    extra = service.get("extra_data")
    if not isinstance(extra, dict):
        raise RuntimeError("HostControl service has no extra_data")
    value = extra.get(key)
    if not isinstance(value, str) or not value.strip():
        raise RuntimeError("HostControl service extra_data has no " + key)
    return value.strip()


@lru_cache(maxsize=1)
def _workos_client_id() -> str:
    return _hostcontrol_extra(_WOS_SERVICE_ID, "client_id")


class Settings:
    def __init__(self) -> None:
        self.sentry_target = parse_sentry_dsn(_require_env("SENTRY_DSN"))
        self.sentry_organization_url = _env("SENTRY_ORGANIZATION_URL").rstrip("/")
        self.sentry_environment = _env("SENTRY_ENVIRONMENT") or _DEFAULT_ENVIRONMENT
        self.sentry_release = _env("SENTRY_RELEASE") or None
        self.workos_api_key = _env("WORKOS_API_KEY") or None
        self.extra_tags = _split_tags(os.environ.get("RECEPTION_EVENT_TAGS"))
        self.allowed_users = _split_csv(os.environ.get("RECEPTION_ALLOWED_USERS"))

        self.workos_client_id = _workos_client_id()
        self.workos_jwks_url = (
            _env("WORKOS_JWKS_URL")
            or f"https://api.workos.com/sso/jwks/{self.workos_client_id}"
        )
        self.workos_issuer = (
            _env("WORKOS_JWT_ISSUER")
            or f"https://api.workos.com/user_management/{self.workos_client_id}"
        )
        self.workos_audience = _env("WORKOS_JWT_AUDIENCE")


def _auth_error(detail: str) -> HTTPException:
    return HTTPException(
        status_code=401,
        detail=detail,
        headers={"WWW-Authenticate": 'Bearer realm="parashell"'},
    )


def _normalize_issuer(value: str) -> str:
    return value.strip().rstrip("/")


def _bearer_token(request: Request) -> str:
    header = request.headers.get("authorization", "")
    prefix = "Bearer "
    if not header.startswith(prefix):
        raise _auth_error("missing bearer token")
    token = header[len(prefix) :].strip()
    if not token:
        raise _auth_error("missing bearer token")
    return token


def _verify_workos_token(request: Request, settings: Settings) -> dict:
    token = _bearer_token(request)
    audience = settings.workos_audience
    try:
        signing_key = request.app.state.jwks_client.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=audience or None,
            leeway=_CLOCK_LEEWAY_SECONDS,
            options={"require": ["exp", "sub"], "verify_aud": bool(audience)},
        )
    except (jwt.InvalidTokenError, jwt.PyJWKClientError) as exc:
        raise _auth_error("invalid bearer token") from exc

    issuer = claims.get("iss")
    if not isinstance(issuer, str) or _normalize_issuer(issuer) != _normalize_issuer(
        settings.workos_issuer
    ):
        raise _auth_error("bearer token was issued by an unexpected issuer")

    token_client_id = claims.get("client_id")
    if token_client_id is not None and token_client_id != settings.workos_client_id:
        raise _auth_error("bearer token was issued for a different client")

    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub:
        raise _auth_error("bearer token is missing a subject")
    return claims


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    app.state.settings = settings
    app.state.rate_limiter = build_rate_limiter(
        "reception", _RATE_LIMIT_MAX_REQUESTS, _RATE_LIMIT_WINDOW_SECONDS
    )
    app.state.jwks_client = jwt.PyJWKClient(settings.workos_jwks_url)
    yield


app = FastAPI(lifespan=lifespan)
register_favicon_routes(app)


@app.get("/healthz")
async def healthz():
    return {"ok": True}


async def _authorize(request: Request, settings: Settings, action: str) -> dict:
    claims = _verify_workos_token(request, settings)
    user_id = claims["sub"]
    limiter = request.app.state.rate_limiter
    if limiter is not None:
        await run_in_threadpool(limiter.check, user_id)

    if settings.allowed_users and user_id not in settings.allowed_users:
        raise HTTPException(
            status_code=403, detail=f"user is not permitted to {action}"
        )
    return claims


async def _file_event(settings: Settings, event: dict) -> ReportResult:
    try:
        return await run_in_threadpool(
            create_sentry_event, settings.sentry_target, event
        )
    except ReportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@app.put("/report", response_model=ReportResult)
async def report(payload: ReportRequest, request: Request):
    settings: Settings = request.app.state.settings

    claims = await _authorize(request, settings, "report")
    user_id = claims["sub"]

    try:
        payload.normalized_steps()
    except ReportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    reporter_email = await run_in_threadpool(
        resolve_reporter_email, claims, user_id, settings.workos_api_key
    )

    event = build_issue_event(
        payload,
        reporter_email,
        user_id,
        settings.extra_tags,
        settings.sentry_environment,
        settings.sentry_release,
    )
    result = await _file_event(settings, event)
    result.event_url = event_search_url(
        settings.sentry_organization_url, result.event_id
    )
    result.reporter_email = reporter_email
    return result


@app.put("/suggest", response_model=ReportResult)
async def suggest(payload: FeatureRequest, request: Request):
    settings: Settings = request.app.state.settings

    claims = await _authorize(request, settings, "suggest")
    user_id = claims["sub"]

    try:
        payload.normalized_use_cases()
    except ReportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    reporter_email = await run_in_threadpool(
        resolve_reporter_email, claims, user_id, settings.workos_api_key
    )

    event = build_feature_event(
        payload,
        reporter_email,
        user_id,
        settings.extra_tags,
        settings.sentry_environment,
        settings.sentry_release,
    )
    result = await _file_event(settings, event)
    result.event_url = event_search_url(
        settings.sentry_organization_url, result.event_id
    )
    result.reporter_email = reporter_email
    return result
