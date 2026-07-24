import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

from favicon import register_favicon_routes
from rate_limit import build_rate_limiter
from core import (
    DropsiteError,
    ReleaseCache,
    ReleaseInfo,
    UpdateDecision,
    build_appcast,
    build_release_info,
    fetch_latest_release,
    is_update_available,
    parse_version,
    select_macos_updates,
)

_DEFAULT_CACHE_TTL_SECONDS = 300.0
_RATE_LIMIT_MAX_REQUESTS = 30
_RATE_LIMIT_WINDOW_SECONDS = 60


def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value or not value.strip():
        raise RuntimeError("missing required environment variable: " + name)
    return value


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name, default) or "").strip()


def _cache_ttl_seconds() -> float:
    raw = _env("DROPSITE_CACHE_TTL_SECONDS")
    if not raw:
        return _DEFAULT_CACHE_TTL_SECONDS
    try:
        value = float(raw)
    except ValueError as exc:
        raise RuntimeError("DROPSITE_CACHE_TTL_SECONDS must be a number") from exc
    if value < 0:
        raise RuntimeError("DROPSITE_CACHE_TTL_SECONDS must not be negative")
    return value


class Settings:
    def __init__(self) -> None:
        self.github_repo = _require_env("GITHUB_REPO").strip().strip("/")
        if "/" not in self.github_repo or not all(self.github_repo.split("/")):
            raise RuntimeError("GITHUB_REPO must be in 'owner/name' form")
        self.github_token = _env("GITHUB_TOKEN") or None
        self.cache_ttl_seconds = _cache_ttl_seconds()


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _load_latest(settings: Settings) -> ReleaseInfo:
    document = fetch_latest_release(settings.github_repo, settings.github_token)
    return build_release_info(document)


async def _resolve_latest(request: Request) -> ReleaseInfo:
    settings: Settings = request.app.state.settings
    cache: ReleaseCache = request.app.state.release_cache
    try:
        return await run_in_threadpool(cache.get, lambda: _load_latest(settings))
    except DropsiteError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


async def _enforce_rate_limit(request: Request) -> None:
    limiter = request.app.state.rate_limiter
    if limiter is None:
        return
    await run_in_threadpool(limiter.check, _client_ip(request))


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    app.state.settings = settings
    app.state.release_cache = ReleaseCache(settings.cache_ttl_seconds)
    app.state.rate_limiter = build_rate_limiter(
        "dropsite", _RATE_LIMIT_MAX_REQUESTS, _RATE_LIMIT_WINDOW_SECONDS
    )
    yield


app = FastAPI(lifespan=lifespan)
register_favicon_routes(app)


@app.get("/healthz")
async def healthz():
    return {"ok": True}


@app.get("/latest", response_model=ReleaseInfo)
async def latest(request: Request):
    await _enforce_rate_limit(request)
    return await _resolve_latest(request)


@app.get("/appcast.xml")
async def appcast(request: Request):
    await _enforce_rate_limit(request)
    release = await _resolve_latest(request)
    try:
        entries = await run_in_threadpool(select_macos_updates, release)
    except DropsiteError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    if not entries:
        raise HTTPException(
            status_code=502, detail="release has no signed macOS disk image"
        )
    xml = build_appcast(release, entries)
    return Response(content=xml, media_type="application/rss+xml")


@app.get("/check", response_model=UpdateDecision)
async def check(request: Request, current: str):
    await _enforce_rate_limit(request)
    try:
        current_version = parse_version(current)
    except DropsiteError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    latest_release = await _resolve_latest(request)
    return UpdateDecision(
        update_available=is_update_available(current_version, latest_release),
        current_version=current_version.normalized(),
        latest=latest_release,
    )
