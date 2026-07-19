import json
import logging
import os
import sys
from contextlib import asynccontextmanager
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.request import Request as UrlRequest, urlopen

import jwt
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

import docs as docs_module
import forum as forum_module
import web as web_module
import wiki as wiki_module
from favicon import register_favicon_routes
from rate_limit import UserRateLimiter
from core import (
    ArticlePagination,
    ArticleSummary,
    GatherContextRequest,
    GatherContextResult,
    GetArticleRequest,
    GetArticleResult,
    HubbleError,
    Source,
    SourceResult,
    WebFetchRequest,
    WebFetchResult,
    WebSearchRequest,
    WebSearchResult,
    render_forum_posts,
    normalize_forum_article,
    truncate_text,
)

_CLOCK_LEEWAY_SECONDS = 10
_DEFAULT_HOSTCONTROL_URL = "https://hostcontrol.parashell.cloud/a.json"
_HOSTCONTROL_SCHEMA = 1
_HOSTCONTROL_USER_AGENT = "PS-Hubble/0.1.0"
_HOSTCONTROL_DEVICE_ID_HEADER = "X-Parashell-D-ID"
_HOSTCONTROL_DEVICE_ID = "backend-hubble"
_WOS_SERVICE_ID = "wos"


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name, default) or "").strip()


def _split_csv(value: str | None) -> frozenset[str]:
    if not value:
        return frozenset()
    return frozenset(item.strip() for item in value.split(",") if item.strip())


logger = logging.getLogger("hubble")


def _configure_logging() -> None:
    level_name = _env("HUBBLE_LOG_LEVEL", "INFO").upper()
    logger.setLevel(getattr(logging, level_name, logging.INFO))
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s %(levelname)s %(name)s %(message)s",
                datefmt="%Y-%m-%dT%H:%M:%S%z",
            )
        )
        logger.addHandler(handler)
    logger.propagate = False


_configure_logging()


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
        self.allowed_users = _split_csv(os.environ.get("HUBBLE_ALLOWED_USERS"))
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


async def _authorized_user(request: Request, settings: Settings) -> str:
    claims = _verify_workos_token(request, settings)
    user_id = claims["sub"]
    await run_in_threadpool(request.app.state.rate_limiter.check, user_id)
    if settings.allowed_users and user_id not in settings.allowed_users:
        raise HTTPException(
            status_code=403, detail="user is not permitted to gather context"
        )
    return user_id


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    app.state.settings = settings
    app.state.rate_limiter = UserRateLimiter("hubble", 120, 60)
    app.state.jwks_client = jwt.PyJWKClient(settings.workos_jwks_url)
    yield


app = FastAPI(lifespan=lifespan)
register_favicon_routes(app)


@app.get("/healthz")
async def healthz():
    return {"ok": True}


def _gather_forum(keywords: list[str], limit: int) -> SourceResult:
    items, total_found, pages_scanned = forum_module.search_forum(keywords, limit)
    return SourceResult(
        source=Source.freecad_forum.value,
        available=True,
        items=items,
        total_found=total_found,
        returned=len(items),
        pages_scanned=pages_scanned,
    )


def _gather_parashell_docs(keywords: list[str], limit: int) -> SourceResult:
    items = docs_module.search_docs(keywords, limit)
    return SourceResult(
        source=Source.parashell_docs.value,
        available=True,
        items=items,
        total_found=len(items),
        returned=len(items),
    )


def _gather_existing_freecad_docs(keywords: list[str], limit: int) -> SourceResult:
    items, total_found, pages_scanned = wiki_module.search_wiki(keywords, limit)
    return SourceResult(
        source=Source.existing_freecad_docs.value,
        available=True,
        items=items,
        total_found=total_found,
        returned=len(items),
        pages_scanned=pages_scanned,
    )


def _gather_one(source: Source, keywords: list[str], limit: int) -> SourceResult:
    if source is Source.freecad_forum:
        return _gather_forum(keywords, limit)
    if source is Source.parashell_docs:
        return _gather_parashell_docs(keywords, limit)
    return _gather_existing_freecad_docs(keywords, limit)


@app.post("/gather-context", response_model=GatherContextResult)
async def gather_context(payload: GatherContextRequest, request: Request):
    settings: Settings = request.app.state.settings
    user_id = await _authorized_user(request, settings)

    try:
        sources = payload.parsed_sources()
        keywords = payload.parsed_keywords()
    except HubbleError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    logger.info(
        "gather_context start user=%s sources=%s keywords=%s limit=%s",
        user_id,
        [source.value for source in sources],
        keywords,
        payload.limit,
    )

    results: list[SourceResult] = []
    for source in sources:
        try:
            results.append(
                await run_in_threadpool(_gather_one, source, keywords, payload.limit)
            )
        except HubbleError as exc:
            logger.exception(
                "gather_context source failed user=%s source=%s status=%s keywords=%s",
                user_id,
                source.value,
                exc.status_code,
                keywords,
            )
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
        except Exception as exc:
            logger.exception(
                "gather_context source crashed user=%s source=%s keywords=%s",
                user_id,
                source.value,
                keywords,
            )
            raise HTTPException(
                status_code=500, detail="internal error while gathering context"
            ) from exc

    return GatherContextResult(keywords=keywords, limit=payload.limit, results=results)


def _article_forum(payload: GetArticleRequest) -> GetArticleResult:
    kind, article_id = normalize_forum_article(payload.article)
    title, posts, total_posts, has_next, url = forum_module.fetch_topic(
        kind, article_id, payload.limit, payload.page
    )
    if not posts:
        raise HubbleError(404, "no forum posts were found for that article")
    rendered = render_forum_posts(posts)
    content, truncated, char_limit, full_length = truncate_text(
        rendered, payload.char_limit_overide
    )
    pagination = ArticlePagination(
        total_posts=total_posts,
        page=payload.page,
        returned=len(posts),
        has_next=has_next,
        next_page=payload.page + 1 if has_next else None,
    )
    return GetArticleResult(
        source=Source.freecad_forum.value,
        article=f"{kind}:{article_id}",
        title=title or f"FreeCAD forum topic {article_id}",
        url=url,
        content=content,
        truncated=truncated,
        char_limit=char_limit,
        full_length=full_length,
        pagination=pagination,
    )


def _article_parashell_docs(payload: GetArticleRequest) -> GetArticleResult:
    title, url, raw = docs_module.fetch_doc(payload.article)
    content, truncated, char_limit, full_length = truncate_text(
        raw, payload.char_limit_overide
    )
    return GetArticleResult(
        source=Source.parashell_docs.value,
        article=payload.article,
        title=title,
        url=url,
        content=content,
        truncated=truncated,
        char_limit=char_limit,
        full_length=full_length,
    )


def _article_existing_freecad_docs(payload: GetArticleRequest) -> GetArticleResult:
    title, url, raw = wiki_module.fetch_article(payload.article)
    if not raw:
        raise HubbleError(404, "no readable content was found for that wiki page")
    content, truncated, char_limit, full_length = truncate_text(
        raw, payload.char_limit_overide
    )
    return GetArticleResult(
        source=Source.existing_freecad_docs.value,
        article=payload.article,
        title=title,
        url=url,
        content=content,
        truncated=truncated,
        char_limit=char_limit,
        full_length=full_length,
    )


def _get_article(payload: GetArticleRequest, source: Source) -> GetArticleResult:
    if source is Source.freecad_forum:
        return _article_forum(payload)
    if source is Source.parashell_docs:
        return _article_parashell_docs(payload)
    return _article_existing_freecad_docs(payload)


@app.post("/get-article", response_model=GetArticleResult)
async def get_article(payload: GetArticleRequest, request: Request):
    settings: Settings = request.app.state.settings
    user_id = await _authorized_user(request, settings)

    try:
        source = payload.parsed_source()
        return await run_in_threadpool(_get_article, payload, source)
    except HubbleError as exc:
        logger.exception(
            "get_article failed user=%s source=%s article=%s status=%s",
            user_id,
            payload.source,
            payload.article,
            exc.status_code,
        )
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except Exception as exc:
        logger.exception(
            "get_article crashed user=%s source=%s article=%s",
            user_id,
            payload.source,
            payload.article,
        )
        raise HTTPException(
            status_code=500, detail="internal error while reading article"
        ) from exc


@app.post("/web-search", response_model=WebSearchResult)
async def web_search(payload: WebSearchRequest, request: Request):
    settings: Settings = request.app.state.settings
    user_id = await _authorized_user(request, settings)

    logger.info(
        "web_search start user=%s type=%s num_results=%s",
        user_id,
        payload.type.value,
        payload.num_results,
    )
    try:
        return await run_in_threadpool(web_module.search, payload)
    except HubbleError as exc:
        logger.exception(
            "web_search failed user=%s status=%s", user_id, exc.status_code
        )
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except Exception as exc:
        logger.exception("web_search crashed user=%s", user_id)
        raise HTTPException(
            status_code=500, detail="internal error while searching the web"
        ) from exc


@app.post("/web-fetch", response_model=WebFetchResult)
async def web_fetch(payload: WebFetchRequest, request: Request):
    settings: Settings = request.app.state.settings
    user_id = await _authorized_user(request, settings)

    logger.info("web_fetch start user=%s url=%s", user_id, payload.url)
    try:
        return await run_in_threadpool(web_module.fetch, payload)
    except HubbleError as exc:
        logger.exception("web_fetch failed user=%s status=%s", user_id, exc.status_code)
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except Exception as exc:
        logger.exception("web_fetch crashed user=%s", user_id)
        raise HTTPException(
            status_code=500, detail="internal error while fetching the page"
        ) from exc


@app.exception_handler(Exception)
async def _log_unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "internal server error"})
