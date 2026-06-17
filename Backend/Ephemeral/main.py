import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, model_validator

from core import PayloadError, object_name, parse_payload

_DEFAULT_OBJECT_PREFIX = "tmp/00000000-0000-0000-0000-000000000000"


def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError("missing required environment variable: " + name)
    return value


class Settings:
    def __init__(self) -> None:
        self.bucket_name = _require_env("EPHEMERAL_BUCKET")
        self.account_id = _require_env("R2_ACCOUNT_ID")
        self.access_key_id = _require_env("R2_ACCESS_KEY_ID")
        self.secret_access_key = _require_env("R2_SECRET_ACCESS_KEY")
        configured_endpoint = os.environ.get("R2_ENDPOINT").strip()
        self.endpoint_url = (
            configured_endpoint or f"https://{self.account_id}.r2.cloudflarestorage.com"
        )
        self.url_ttl_seconds = int(os.environ.get("URL_TTL_SECONDS"))
        self.max_payload_bytes = int(
            os.environ.get("MAX_PAYLOAD_BYTES", str(25 * 1024 * 1024))
        )
        self.object_prefix = os.environ.get(
            "OBJECT_PREFIX", _DEFAULT_OBJECT_PREFIX
        ).strip()
        if self.url_ttl_seconds <= 0 or self.url_ttl_seconds > 7 * 24 * 3600:
            raise RuntimeError("URL_TTL_SECONDS must be between 1 and 604800")
        if self.max_payload_bytes <= 0:
            raise RuntimeError("MAX_PAYLOAD_BYTES must be positive")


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

    def store_and_sign(self, payload: bytes, content_type: str) -> tuple[str, datetime]:
        name = object_name(content_type, self._settings.object_prefix)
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
    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(status_code=502, detail="failed to store payload") from exc

    return OffloadResponse(
        url=url,
        expires_at=expires_at.isoformat(),
        expires_in=settings.url_ttl_seconds,
    )
