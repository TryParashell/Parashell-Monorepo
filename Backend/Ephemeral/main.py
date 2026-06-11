import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import google.auth
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.api_core.exceptions import GoogleAPIError
from google.cloud import storage
from pydantic import BaseModel, model_validator

from core import PayloadError, object_name, parse_payload

_SIGNING_SCOPES = ["https://www.googleapis.com/auth/cloud-platform"]


def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError("missing required environment variable: " + name)
    return value


class Settings:
    def __init__(self) -> None:
        self.bucket_name = _require_env("EPHEMERAL_BUCKET")
        self.signer_email = _require_env("GCS_SIGNER_SA")
        self.url_ttl_seconds = int(os.environ.get("URL_TTL_SECONDS", "3600"))
        self.max_payload_bytes = int(
            os.environ.get("MAX_PAYLOAD_BYTES", str(25 * 1024 * 1024))
        )
        self.object_prefix = os.environ.get("OBJECT_PREFIX", "offload").strip()
        if self.url_ttl_seconds <= 0 or self.url_ttl_seconds > 7 * 24 * 3600:
            raise RuntimeError("URL_TTL_SECONDS must be between 1 and 604800")
        if self.max_payload_bytes <= 0:
            raise RuntimeError("MAX_PAYLOAD_BYTES must be positive")


class Signer:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = storage.Client()
        self._bucket = self._client.bucket(settings.bucket_name)
        self._credentials, _ = google.auth.default(scopes=_SIGNING_SCOPES)

    def _access_token(self) -> str:
        if not self._credentials.valid:
            self._credentials.refresh(GoogleAuthRequest())
        return self._credentials.token

    def store_and_sign(self, payload: bytes, content_type: str) -> tuple[str, datetime]:
        name = object_name(content_type, self._settings.object_prefix)
        blob = self._bucket.blob(name)
        blob.upload_from_string(payload, content_type=content_type)
        token = self._access_token()
        expiration = timedelta(seconds=self._settings.url_ttl_seconds)
        url = blob.generate_signed_url(
            version="v4",
            expiration=expiration,
            method="GET",
            response_type=content_type,
            service_account_email=self._settings.signer_email,
            access_token=token,
        )
        expires_at = datetime.now(timezone.utc) + expiration
        return url, expires_at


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
    app.state.signer = Signer(settings)
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/healthz")
async def healthz():
    return {"ok": True}


@app.post("/offload", response_model=OffloadResponse)
async def offload(payload: OffloadRequest, request: Request):
    settings: Settings = request.app.state.settings
    signer: Signer = request.app.state.signer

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
            signer.store_and_sign, raw, content_type
        )
    except GoogleAPIError as exc:
        raise HTTPException(status_code=502, detail="failed to store payload") from exc

    return OffloadResponse(
        url=url,
        expires_at=expires_at.isoformat(),
        expires_in=settings.url_ttl_seconds,
    )
