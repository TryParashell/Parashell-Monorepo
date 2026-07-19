import hashlib
import json
import os
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.request import Request as UrlRequest, urlopen

import jwt
from upstash_ratelimit import Ratelimit, SlidingWindow
from upstash_redis import Redis
from fastapi import Request
from litellm.proxy._types import ProxyException, UserAPIKeyAuth

_CLOCK_LEEWAY_SECONDS = 10
_WORKOS_API_BASE = "https://api.workos.com"
_DEFAULT_HOSTCONTROL_URL = "https://hostcontrol.parashell.cloud/a.json"
_HOSTCONTROL_SCHEMA = 1
_HOSTCONTROL_USER_AGENT = "PS-API/0.1.0"
_HOSTCONTROL_DEVICE_ID_HEADER = "X-Parashell-D-ID"
_HOSTCONTROL_DEVICE_ID = "backend-api"
_WOS_SERVICE_ID = "wos"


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


def _default_workos_issuer(client_id: str) -> str:
    return f"{_WORKOS_API_BASE}/user_management/{client_id}"


@lru_cache(maxsize=1)
def _jwks_client() -> jwt.PyJWKClient:
    client_id = _workos_client_id()
    jwks_url = _env("WORKOS_JWKS_URL") or (
        f"https://api.workos.com/sso/jwks/{client_id}"
    )
    return jwt.PyJWKClient(jwks_url)


def _decode_workos_access_token(token: str) -> dict:
    client_id = _workos_client_id()
    try:
        signing_key = _jwks_client().get_signing_key_from_jwt(token)
        audience = _env("WORKOS_JWT_AUDIENCE")
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            issuer=_env("WORKOS_JWT_ISSUER") or _default_workos_issuer(client_id),
            audience=audience or None,
            leeway=_CLOCK_LEEWAY_SECONDS,
            options={"require": ["exp", "sub"], "verify_aud": bool(audience)},
        )
    except (jwt.InvalidTokenError, jwt.PyJWKClientError, RuntimeError) as exc:
        raise ProxyException(
            message="Invalid or expired WorkOS access token",
            type="authentication_error",
            param="api_key",
            code=401,
        ) from exc

    token_client_id = claims.get("client_id")
    if token_client_id != client_id:
        raise ProxyException(
            message="WorkOS access token was issued for a different client",
            type="authentication_error",
            param="api_key",
            code=401,
        )

    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub:
        raise ProxyException(
            message="WorkOS access token is missing a subject",
            type="authentication_error",
            param="api_key",
            code=401,
        )
    return claims


@lru_cache(maxsize=1)
def _rate_limiter() -> Ratelimit:
    return Ratelimit(
        redis=Redis.from_env(),
        limiter=SlidingWindow(max_requests=120, window=60),
        prefix="parashell:api:ratelimit",
    )


def _rate_limit_user(user_id: str) -> None:
    identifier = hashlib.sha256(user_id.encode("utf-8")).hexdigest()
    result = _rate_limiter().limit(identifier)
    if result.allowed:
        return
    raise ProxyException(
        message="Rate limit exceeded",
        type="rate_limit_error",
        param="api_key",
        code=429,
    )

def _token_fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _claim_str(claims: dict, *names: str) -> str | None:
    for name in names:
        value = claims.get(name)
        if isinstance(value, str) and value:
            return value
    return None


async def user_api_key_auth(request: Request, api_key: str) -> UserAPIKeyAuth:
    claims = _decode_workos_access_token(api_key)
    user_id = claims["sub"]
    _rate_limit_user(user_id)
    org_id = _claim_str(claims, "org_id", "organization_id")
    email = _claim_str(claims, "email")

    return UserAPIKeyAuth(
        api_key=_token_fingerprint(api_key),
        user_id=user_id,
        end_user_id=user_id,
        user_email=email,
        org_id=org_id,
        team_id=org_id,
        metadata={
            "auth_provider": "workos",
            "workos_user_id": user_id,
            **({"workos_org_id": org_id} if org_id else {}),
        },
    )
