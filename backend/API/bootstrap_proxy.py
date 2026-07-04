import os
import subprocess
from typing import Iterable

import httpx
import startup  # noqa: F401 - generates /app/generated_config.yaml on import
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from starlette.background import BackgroundTask


INTERNAL_PORT = int(os.environ.get("LITELLM_INTERNAL_PORT", "4000"))
UPSTREAM_BASE = f"http://127.0.0.1:{INTERNAL_PORT}"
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


def _filtered_headers(items: Iterable[tuple[str, str]]) -> dict[str, str]:
    return {
        key: value
        for key, value in items
        if key.lower() not in HOP_BY_HOP_HEADERS and key.lower() != "host"
    }


def _start_litellm() -> None:
    global _litellm_process
    if _litellm_process and _litellm_process.poll() is None:
        return

    _litellm_process = subprocess.Popen(
        [
            "/app/.venv/bin/litellm",
            "--config",
            "/app/generated_config.yaml",
            "--host",
            "127.0.0.1",
            "--port",
            str(INTERNAL_PORT),
            "--num_workers",
            "1",
            "--run_gunicorn",
            "--max_requests_before_restart",
            "2000000",
        ]
    )


async def _upstream_ready() -> bool:
    try:
        async with httpx.AsyncClient(timeout=1.0) as client:
            response = await client.get(f"{UPSTREAM_BASE}/health/liveliness")
        return response.status_code < 500
    except httpx.HTTPError:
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
    if await _upstream_ready():
        return JSONResponse({"status": "ready"})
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
    _start_litellm()

    if _litellm_process and _litellm_process.poll() is not None:
        return JSONResponse(
            {"error": "LiteLLM process exited before serving requests"},
            status_code=502,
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

    async def close_upstream() -> None:
        await upstream_response.aclose()
        await client.aclose()

    return StreamingResponse(
        upstream_response.aiter_raw(),
        status_code=upstream_response.status_code,
        headers=_filtered_headers(upstream_response.headers.items()),
        background=BackgroundTask(close_upstream),
    )
