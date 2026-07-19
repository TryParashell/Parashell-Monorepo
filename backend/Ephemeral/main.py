import os
import json
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request as UrlRequest, urlopen

import boto3
import jwt
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, model_validator

from core import (
    PayloadError,
    UserIdError,
    object_name,
    parse_payload,
    user_object_prefix,
)
from favicon import register_favicon_routes
from rate_limit import UserRateLimiter

_DEFAULT_PREFIX_ROOT = "prd"
_SERVICE_TOKEN_MAX_LIFETIME = 30
_CLOCK_LEEWAY_SECONDS = 10
_USER_TOKEN_HEADER = "X-Parashell-User-Token"
_DEFAULT_HOSTCONTROL_URL = "https://hostcontrol.parashell.cloud/a.json"
_HOSTCONTROL_SCHEMA = 1
_HOSTCONTROL_USER_AGENT = "PS-Ephemeral/0.1.0"
_HOSTCONTROL_DEVICE_ID_HEADER = "X-Parashell-D-ID"
_HOSTCONTROL_DEVICE_ID = "backend-ephemeral"
_WOS_SERVICE_ID = "wos"
_DEFAULT_SERVICE_JWT_ISSUER = "agentui"
_DEFAULT_SERVICE_JWT_AUDIENCE = "ephemeral"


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


def _split_csv(value: str | None) -> frozenset[str]:
    if not value:
        return frozenset()
    return frozenset(item.strip() for item in value.split(",") if item.strip())


class Settings:
    def __init__(self) -> None:
        self.bucket_name = _require_env("EPHEMERAL_BUCKET")
        self.account_id = _require_env("R2_ACCOUNT_ID")
        self.access_key_id = _require_env("R2_ACCESS_KEY_ID")
        self.secret_access_key = _require_env("R2_SECRET_ACCESS_KEY")
        configured_endpoint = (os.environ.get("R2_ENDPOINT") or "").strip()
        self.endpoint_url = (
            configured_endpoint or f"https://{self.account_id}.r2.cloudflarestorage.com"
        )
        self.url_ttl_seconds = int(os.environ.get("URL_TTL_SECONDS"))
        self.max_payload_bytes = int(
            os.environ.get("MAX_PAYLOAD_BYTES", str(25 * 1024 * 1024))
        )
        self.prefix_root = (
            os.environ.get("OBJECT_PREFIX_ROOT", _DEFAULT_PREFIX_ROOT).strip()
            or _DEFAULT_PREFIX_ROOT
        )

        self.service_jwt_secret = _require_env("EPHEMERAL_JWT_SECRET")
        self.service_jwt_issuer = (
            os.environ.get("EPHEMERAL_JWT_ISSUER", "").strip()
            or _DEFAULT_SERVICE_JWT_ISSUER
        )
        self.service_jwt_audience = (
            os.environ.get("EPHEMERAL_JWT_AUDIENCE", "").strip()
            or _DEFAULT_SERVICE_JWT_AUDIENCE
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

        self.allowed_users = _split_csv(os.environ.get("EPHEMERAL_ALLOWED_USERS"))
        self.url_ttl_seconds = int(os.environ.get("URL_TTL_SECONDS", "0"))

        if self.url_ttl_seconds <= 0 or self.url_ttl_seconds > 7 * 24 * 3600:
            raise RuntimeError("URL_TTL_SECONDS must be between 1 and 604800")
        if self.max_payload_bytes <= 0:
            raise RuntimeError("MAX_PAYLOAD_BYTES must be positive")


class AuthError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class Authenticator:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._jwks_client = jwt.PyJWKClient(settings.workos_jwks_url)

    def _verify_service_token(self, token: str) -> str:
        try:
            payload = jwt.decode(
                token,
                self._settings.service_jwt_secret,
                algorithms=["HS256"],
                issuer=self._settings.service_jwt_issuer,
                audience=self._settings.service_jwt_audience,
                leeway=_CLOCK_LEEWAY_SECONDS,
                options={"require": ["exp", "iat", "sub"]},
            )
        except jwt.InvalidTokenError as exc:
            raise AuthError(401, "invalid service token") from exc

        lifetime = int(payload["exp"]) - int(payload["iat"])
        if lifetime <= 0 or lifetime > _SERVICE_TOKEN_MAX_LIFETIME:
            raise AuthError(401, "service token lifetime is not permitted")

        sub = payload.get("sub")
        if not isinstance(sub, str) or not sub:
            raise AuthError(401, "service token is missing a subject")
        return sub

    def _verify_user_token(self, token: str) -> str:
        try:
            signing_key = self._jwks_client.get_signing_key_from_jwt(token)
        except jwt.PyJWKClientError as exc:
            raise AuthError(401, "unable to resolve user token signing key") from exc
        except jwt.InvalidTokenError as exc:
            raise AuthError(401, "invalid user token") from exc

        verify_audience = bool(self._settings.workos_audience)
        try:
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience=self._settings.workos_audience or None,
                issuer=self._settings.workos_issuer,
                leeway=_CLOCK_LEEWAY_SECONDS,
                options={"require": ["exp", "sub"], "verify_aud": verify_audience},
            )
        except jwt.InvalidTokenError as exc:
            raise AuthError(401, "invalid user token") from exc

        if claims.get("client_id") != self._settings.workos_client_id:
            raise AuthError(401, "user token was issued for a different client")

        sub = claims.get("sub")
        if not isinstance(sub, str) or not sub:
            raise AuthError(401, "user token is missing a subject")
        return sub

    def authenticate(self, service_token: str, user_token: str) -> tuple[str, str]:
        service_sub = self._verify_service_token(service_token)
        user_sub = self._verify_user_token(user_token)

        if service_sub != user_sub:
            raise AuthError(401, "service token subject does not match user")

        allowed = self._settings.allowed_users
        if allowed and user_sub not in allowed:
            raise AuthError(403, "user is not permitted to write")

        try:
            return user_sub, user_object_prefix(self._settings.prefix_root, user_sub)
        except UserIdError as exc:
            raise AuthError(401, "user identifier is not permitted") from exc


class Signer:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.endpoint_url,
            aws_access_key_id=settings.access_key_id,
            aws_secret_access_key=settings.secret_access_key,
            region_name="auto",
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                retries={"max_attempts": 3, "mode": "standard"},
            ),
        )

    def store_and_sign(
        self, payload: bytes, content_type: str, prefix: str
    ) -> tuple[str, datetime]:
        name = object_name(content_type, prefix)
        self._client.put_object(
            Bucket=self._settings.bucket_name,
            Key=name,
            Body=payload,
            ContentType=content_type,
        )
        expires_in = self._settings.url_ttl_seconds
        url = self._client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self._settings.bucket_name,
                "Key": name,
                "ResponseContentType": content_type,
            },
            ExpiresIn=expires_in,
        )
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
        return url, expires_at


def _bearer_token(request: Request) -> str:
    header = request.headers.get("authorization", "")
    prefix = "Bearer "
    if not header.startswith(prefix):
        raise AuthError(401, "missing bearer service token")
    token = header[len(prefix) :].strip()
    if not token:
        raise AuthError(401, "missing bearer service token")
    return token


def _user_token(request: Request) -> str:
    token = request.headers.get(_USER_TOKEN_HEADER, "").strip()
    if not token:
        raise AuthError(401, "missing user token")
    return token


class OffloadRequest(BaseModel):
    data_url: str | None = None
    data: str | None = None
    content_type: str | None = None

    @model_validator(mode="after")
    def _require_source(self) -> "OffloadRequest":
        if self.data_url is None and self.data is None:
            raise ValueError("either data_url or data is required")
        return self


class OffloadResponse(BaseModel):
    url: str
    expires_at: str
    expires_in: int


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    app.state.settings = settings
    app.state.rate_limiter = UserRateLimiter("ephemeral", 20, 60)
    app.state.signer = Signer(settings)
    app.state.authenticator = Authenticator(settings)
    yield


app = FastAPI(lifespan=lifespan)
register_favicon_routes(app)


@app.get("/healthz")
async def healthz():
    return {"ok": True}


@app.post("/offload", response_model=OffloadResponse)
async def offload(payload: OffloadRequest, request: Request):
    settings: Settings = request.app.state.settings
    signer: Signer = request.app.state.signer
    authenticator: Authenticator = request.app.state.authenticator

    try:
        service_token = _bearer_token(request)
        user_token = _user_token(request)
        user_id, prefix = await run_in_threadpool(
            authenticator.authenticate, service_token, user_token
        )
        await run_in_threadpool(request.app.state.rate_limiter.check, user_id)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    try:
        raw, content_type = parse_payload(
            payload.data_url, payload.data, payload.content_type
        )
    except PayloadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if len(raw) > settings.max_payload_bytes:
        raise HTTPException(
            status_code=413, detail="payload exceeds maximum allowed size"
        )

    try:
        url, expires_at = await run_in_threadpool(
            signer.store_and_sign, raw, content_type, prefix
        )
    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(status_code=502, detail="failed to store payload") from exc

    return OffloadResponse(
        url=url,
        expires_at=expires_at.isoformat(),
        expires_in=settings.url_ttl_seconds,
    )
