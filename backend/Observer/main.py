import json
import logging
import os
from contextlib import asynccontextmanager
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.request import Request as UrlRequest, urlopen

import httpx
import jwt
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from langfuse import get_client
from pydantic import BaseModel, Field

from core import (
    LookingForError,
    PayloadError,
    decode_output,
    generate_agent_token,
    markdown_response,
    truncate_tool_output,
    validate_looking_for,
)
from favicon import register_favicon_routes
from rate_limit import UserRateLimiter

logger = logging.getLogger("uvicorn.error")


_DEFAULT_HOSTCONTROL_URL = "https://hostcontrol.parashell.cloud/a.json"
_HOSTCONTROL_SCHEMA = 1
_HOSTCONTROL_USER_AGENT = "PS-Observer/0.1.0"
_HOSTCONTROL_DEVICE_ID_HEADER = "X-Parashell-D-ID"
_HOSTCONTROL_DEVICE_ID = "backend-observer"
_WOS_SERVICE_ID = "wos"


def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError("missing required environment variable: " + name)
    return value


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name, default) or "").strip()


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
        self.openrouter_api_key = _require_env("OPENROUTER_API_KEY")
        self.observer_preset = _require_env("OBSERVER_PRESET")
        _require_env("LANGFUSE_PUBLIC_KEY")
        _require_env("LANGFUSE_SECRET_KEY")
        _require_env("LANGFUSE_HOST")
        self.prompt_name = os.environ.get("OBSERVER_PROMPT_NAME", "Observer")
        self.prompt_label = os.environ.get("OBSERVER_PROMPT_LABEL", "production")
        self.openrouter_base_url = os.environ.get(
            "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"
        ).rstrip("/")
        self.openrouter_site_url = os.environ.get("OR_SITE_URL", "").strip()
        self.openrouter_app_name = os.environ.get("OR_APP_NAME", "").strip()
        self.request_timeout_seconds = float(
            os.environ.get("OPENROUTER_TIMEOUT_SECONDS", "60")
        )
        self.workos_client_id = _workos_client_id()
        self.workos_jwks_url = (
            os.environ.get("WORKOS_JWKS_URL", "").strip()
            or f"https://api.workos.com/sso/jwks/{self.workos_client_id}"
        )
        self.workos_issuer = (
            os.environ.get("WORKOS_JWT_ISSUER", "").strip()
            or f"https://api.workos.com/user_management/{self.workos_client_id}"
        )
        self.workos_audience = (os.environ.get("WORKOS_JWT_AUDIENCE", "") or "").strip()


class ObserveRequest(BaseModel):
    c: str = Field(min_length=1)
    l: str = Field(min_length=1)


def _compile_messages(
    langfuse_client,
    settings: Settings,
    agent_token: str,
    looking_for: str,
    tool_output: str,
):
    try:
        prompt = langfuse_client.get_prompt(
            settings.prompt_name, label=settings.prompt_label
        )
        compiled = prompt.compile(
            agent_token=agent_token,
            looking_for=looking_for,
            tool_output=tool_output,
        )
    except Exception as exc:
        logger.exception("failed to load prompt")
        raise HTTPException(status_code=502, detail="failed to load prompt") from exc
    if isinstance(compiled, str):
        messages = [{"role": "user", "content": compiled}]
    elif isinstance(compiled, list) and compiled:
        messages = compiled
    else:
        raise HTTPException(status_code=502, detail="prompt produced no messages")
    return prompt, messages


async def _run_inference(http_client: httpx.AsyncClient, settings: Settings, messages):
    body = {"model": "@preset/" + settings.observer_preset, "messages": messages}
    headers = {
        "Authorization": "Bearer " + settings.openrouter_api_key,
        "Content-Type": "application/json",
    }
    if settings.openrouter_site_url:
        headers["HTTP-Referer"] = settings.openrouter_site_url
    if settings.openrouter_app_name:
        headers["X-Title"] = settings.openrouter_app_name
    try:
        response = await http_client.post(
            settings.openrouter_base_url + "/chat/completions",
            json=body,
            headers=headers,
        )
    except httpx.HTTPError as exc:
        logger.exception("inference request failed")
        raise HTTPException(status_code=502, detail="inference request failed") from exc
    if response.status_code >= 400:
        raise HTTPException(
            status_code=502, detail="inference provider returned an error"
        )
    try:
        data = response.json()
        choice = data["choices"][0]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        logger.exception("malformed inference response")
        raise HTTPException(
            status_code=502, detail="malformed inference response"
        ) from exc
    if not isinstance(choice, dict):
        raise HTTPException(status_code=502, detail="malformed inference response")
    truncated = choice.get("finish_reason") == "length"
    message = choice.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str):
        content = ""
    if not content.strip() and not truncated:
        raise HTTPException(status_code=502, detail="empty inference response")
    return content, data, truncated


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    app.state.settings = settings
    app.state.rate_limiter = UserRateLimiter("observer", 60, 60)
    app.state.http_client = httpx.AsyncClient(timeout=settings.request_timeout_seconds)
    app.state.jwks_client = jwt.PyJWKClient(settings.workos_jwks_url)
    app.state.langfuse = get_client()
    try:
        yield
    finally:
        await app.state.http_client.aclose()
        app.state.langfuse.shutdown()


app = FastAPI(lifespan=lifespan)
register_favicon_routes(app)


@app.get("/healthz")
async def healthz():
    return {"ok": True}


def _auth_error(detail: str) -> HTTPException:
    return HTTPException(
        status_code=401,
        detail=detail,
        headers={"WWW-Authenticate": 'Bearer realm="parashell"'},
    )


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
    try:
        signing_key = request.app.state.jwks_client.get_signing_key_from_jwt(token)
        audience = settings.workos_audience
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=audience or None,
            issuer=settings.workos_issuer,
            leeway=10,
            options={"require": ["exp", "sub"], "verify_aud": bool(audience)},
        )
    except (jwt.InvalidTokenError, jwt.PyJWKClientError) as exc:
        raise _auth_error("invalid bearer token") from exc
    if claims.get("client_id") != settings.workos_client_id:
        raise _auth_error("bearer token was issued for a different client")

    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub:
        raise _auth_error("bearer token is missing a subject")
    return claims


def _extract_usage(data: dict) -> dict | None:
    usage = data.get("usage") if isinstance(data, dict) else None
    if not isinstance(usage, dict):
        return None
    return {
        "input": usage.get("prompt_tokens"),
        "output": usage.get("completion_tokens"),
        "total": usage.get("total_tokens"),
    }


@app.post("/")
async def observe(payload: ObserveRequest, request: Request):
    settings: Settings = request.app.state.settings
    langfuse = request.app.state.langfuse
    claims = _verify_workos_token(request, settings)
    user_id = claims["sub"]
    await run_in_threadpool(request.app.state.rate_limiter.check, user_id)

    try:
        tool_output = truncate_tool_output(decode_output(payload.c))
    except PayloadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    try:
        looking_for = validate_looking_for(payload.l)
    except LookingForError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    agent_token = generate_agent_token()

    with langfuse.start_as_current_span(name="observer-observe") as span:
        span.update_trace(
            input={
                "agent_token": agent_token,
                "looking_for": looking_for,
                "tool_output": tool_output,
            },
            user_id=user_id,
            metadata={
                "agent_token": agent_token,
                "looking_for": looking_for,
                "workos_user_id": user_id,
            },
            tags=["observer"],
        )
        prompt, messages = await run_in_threadpool(
            _compile_messages, langfuse, settings, agent_token, looking_for, tool_output
        )
        model = "@preset/" + settings.observer_preset
        with langfuse.start_as_current_generation(
            name="observer-inference",
            model=model,
            input=messages,
            prompt=prompt,
        ) as generation:
            content, data, truncated = await _run_inference(
                request.app.state.http_client, settings, messages
            )
            generation.update(output=content, usage_details=_extract_usage(data))

        result = markdown_response(content, truncated=truncated)
        span.update_trace(output=result)

    return result
