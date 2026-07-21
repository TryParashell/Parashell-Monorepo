import os
import subprocess
import asyncio
import time
from typing import Iterable

import httpx
import startup  # noqa: F401 - generates /app/generated_config.yaml on import
from error_sanitizer import sanitize_error_body
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from starlette.background import BackgroundTask


INTERNAL_PORT = int(os.environ.get("LITELLM_INTERNAL_PORT", "4000"))
UPSTREAM_BASE = f"http://127.0.0.1:{INTERNAL_PORT}"
UPSTREAM_START_TIMEOUT = float(os.environ.get("LITELLM_START_TIMEOUT", "120"))
HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
}

app = FastAPI()
_litellm_process: subprocess.Popen | None = None
_litellm_start_error: str | None = None


def _filtered_headers(items: Iterable[tuple[str, str]]) -> dict[str, str]:
    return {
        key: value
        for key, value in items
        if key.lower() not in HOP_BY_HOP_HEADERS and key.lower() != "host"
    }


def _start_litellm() -> None:
    global _litellm_process, _litellm_start_error
    if _litellm_process and _litellm_process.poll() is None:
        return

    _litellm_start_error = None
    try:
        _litellm_process = subprocess.Popen(
            [
                "/app/.venv/bin/litellm",
                "--config",
                "/app/generated_config.yaml",
                "--host",
                "127.0.0.1",
                "--port",
                str(INTERNAL_PORT),
            ],
            cwd="/app",
            env={**os.environ, "PORT": str(INTERNAL_PORT)},
        )
        print(
            f"Started LiteLLM proxy pid={_litellm_process.pid} "
            f"on 127.0.0.1:{INTERNAL_PORT}",
            flush=True,
        )
    except OSError as exc:
        _litellm_start_error = str(exc)
        print(f"Failed to start LiteLLM proxy: {_litellm_start_error}", flush=True)


async def _upstream_ready() -> bool:
    try:
        async with httpx.AsyncClient(timeout=1.0) as client:
            response = await client.get(f"{UPSTREAM_BASE}/health/liveliness")
        return response.status_code < 500
    except httpx.HTTPError:
        return False


async def _wait_for_upstream(timeout: float = UPSTREAM_START_TIMEOUT) -> bool:
    _start_litellm()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _litellm_start_error:
            return False
        if _litellm_process and _litellm_process.poll() is not None:
            return False
        if await _upstream_ready():
            return True
        await asyncio.sleep(0.5)
    return False


@app.on_event("startup")
async def start_litellm() -> None:
    _start_litellm()


@app.on_event("shutdown")
async def stop_litellm() -> None:
    if _litellm_process and _litellm_process.poll() is None:
        _litellm_process.terminate()
        try:
            _litellm_process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _litellm_process.kill()


@app.get("/health/liveliness")
async def liveliness() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/readiness")
async def readiness() -> Response:
    if await _wait_for_upstream():
        return JSONResponse({"status": "ready"})
    if _litellm_start_error:
        return JSONResponse(
            {"status": "error", "error": _litellm_start_error},
            status_code=502,
        )
    if _litellm_process and _litellm_process.poll() is not None:
        return JSONResponse(
            {"status": "error", "exit_code": _litellm_process.returncode},
            status_code=502,
        )
    return JSONResponse(
        {"status": "starting"},
        status_code=503,
        headers={"Retry-After": "2"},
    )


@app.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
)
async def proxy(path: str, request: Request) -> Response:
    if not await _wait_for_upstream():
        if _litellm_start_error:
            return JSONResponse(
                {"error": f"LiteLLM failed to start: {_litellm_start_error}"},
                status_code=502,
            )
        if _litellm_process and _litellm_process.poll() is not None:
            return JSONResponse(
                {
                    "error": "LiteLLM process exited before serving requests",
                    "exit_code": _litellm_process.returncode,
                },
                status_code=502,
            )
        return JSONResponse(
            {"error": "LiteLLM did not become ready before the startup timeout"},
            status_code=503,
            headers={"Retry-After": "2"},
        )

    upstream_url = httpx.URL(
        f"{UPSTREAM_BASE}/{path}",
        query=request.url.query.encode("utf-8"),
    )
    body = await request.body()
    client = httpx.AsyncClient(timeout=None)
    upstream_request = client.build_request(
        request.method,
        upstream_url,
        headers=_filtered_headers(request.headers.items()),
        content=body,
    )

    try:
        upstream_response = await client.send(upstream_request, stream=True)
    except httpx.HTTPError:
        await client.aclose()
        return JSONResponse(
            {"error": "LiteLLM is still starting"},
            status_code=503,
            headers={"Retry-After": "2"},
        )

    if upstream_response.status_code >= 400:
        raw_body = await upstream_response.aread()
        retry_after = upstream_response.headers.get("retry-after")
        await upstream_response.aclose()
        await client.aclose()
        headers = {"Retry-After": retry_after} if retry_after else None
        return JSONResponse(
            sanitize_error_body(upstream_response.status_code, raw_body),
            status_code=upstream_response.status_code,
            headers=headers,
        )

    async def close_upstream() -> None:
        await upstream_response.aclose()
        await client.aclose()

    return StreamingResponse(
        upstream_response.aiter_raw(),
        status_code=upstream_response.status_code,
        headers=_filtered_headers(upstream_response.headers.items()),
        background=BackgroundTask(close_upstream),
    )
