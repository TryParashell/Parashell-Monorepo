from __future__ import annotations

import asyncio
import types

import httpx
import pytest


class FakeRequest:
    def __init__(self, method="POST", query="a=1", headers=None, body=b"payload"):
        self.method = method
        self.url = types.SimpleNamespace(query=query)
        self.headers = headers or {
            "Host": "public.example",
            "Authorization": "Bearer user-token",
            "Content-Type": "application/json",
            "Connection": "keep-alive",
        }
        self._body = body

    async def body(self):
        return self._body


class FakeProcess:
    def __init__(self, poll_values=None, returncode=7):
        self._poll_values = list(poll_values or [None])
        self.returncode = returncode
        self.terminated = False
        self.killed = False
        self.waited = False

    def poll(self):
        if len(self._poll_values) > 1:
            return self._poll_values.pop(0)
        return self._poll_values[0]

    def terminate(self):
        self.terminated = True

    def kill(self):
        self.killed = True

    def wait(self, timeout=None):
        self.waited = True
        return self.returncode


def run(coro):
    return asyncio.run(coro)


@pytest.mark.parametrize(
    "method", ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]
)
def test_proxy_forwards_supported_methods_with_body_query_and_filtered_headers(
    proxy, monkeypatch, method
):
    sent = {}

    class UpstreamResponse:
        status_code = 202
        headers = {
            "Content-Type": "application/json",
            "Transfer-Encoding": "chunked",
            "X-Upstream": "ok",
        }

        async def aiter_raw(self):
            yield b"{}"

        async def aclose(self):
            sent["response_closed"] = True

    class Client:
        def __init__(self, timeout=None):
            sent["timeout"] = timeout

        def build_request(self, request_method, url, headers, content):
            sent.update(
                method=request_method, url=str(url), headers=headers, content=content
            )
            return {"built": True}

        async def send(self, request, stream=False):
            sent["request"] = request
            sent["stream"] = stream
            return UpstreamResponse()

        async def aclose(self):
            sent["client_closed"] = True

    monkeypatch.setattr(proxy, "_wait_for_upstream", lambda: asyncio.sleep(0, True))
    monkeypatch.setattr(proxy.httpx, "AsyncClient", Client)

    response = run(proxy.proxy("v1/chat/completions", FakeRequest(method=method)))

    assert response.status_code == 202
    assert response.headers == {"content-type": "application/json", "x-upstream": "ok"}
    assert sent["method"] == method
    assert sent["url"] == f"{proxy.UPSTREAM_BASE}/v1/chat/completions?a=1"
    assert sent["headers"] == {
        "Authorization": "Bearer user-token",
        "Content-Type": "application/json",
    }
    assert sent["content"] == b"payload"
    assert sent["stream"] is True
    assert sent["timeout"] is None


@pytest.mark.parametrize(
    "start_error,process,expected_status,expected_body,expected_retry",
    [
        (
            "permission denied",
            None,
            502,
            "LiteLLM failed to start: permission denied",
            False,
        ),
        (
            None,
            FakeProcess([1], returncode=9),
            502,
            "LiteLLM process exited before serving requests",
            False,
        ),
        (
            None,
            None,
            503,
            "LiteLLM did not become ready before the startup timeout",
            True,
        ),
    ],
)
def test_proxy_returns_specific_startup_failures(
    proxy,
    monkeypatch,
    start_error,
    process,
    expected_status,
    expected_body,
    expected_retry,
):
    proxy._litellm_start_error = start_error
    proxy._litellm_process = process
    monkeypatch.setattr(proxy, "_wait_for_upstream", lambda: asyncio.sleep(0, False))

    response = run(proxy.proxy("anything", FakeRequest()))

    assert response.status_code == expected_status
    assert expected_body in str(response.content)
    assert ("retry-after" in response.headers) is expected_retry


def test_proxy_sanitizes_upstream_error_body_and_preserves_status(proxy, monkeypatch):
    leaky = (
        b'{"error": {"message": "litellm.APIConnectionError: OpenrouterException '
        b"- Response payload is not completed: <TransferEncodingError: 400>\\n"
        b'Traceback (most recent call last):", "type": "APIConnectionError"}}'
    )
    closed = {}

    class UpstreamResponse:
        status_code = 500
        headers = httpx.Headers(
            {"Content-Type": "application/json", "X-Internal": "leak"}
        )

        async def aread(self):
            return leaky

        async def aclose(self):
            closed["response"] = True

    class Client:
        def build_request(self, *args, **kwargs):
            return object()

        async def send(self, request, stream=False):
            return UpstreamResponse()

        async def aclose(self):
            closed["client"] = True

    monkeypatch.setattr(proxy, "_wait_for_upstream", lambda: asyncio.sleep(0, True))
    monkeypatch.setattr(proxy.httpx, "AsyncClient", lambda timeout=None: Client())

    response = run(proxy.proxy("v1/chat/completions", FakeRequest()))

    assert response.status_code == 500
    body = str(response.content)
    for leak in ("OpenrouterException", "TransferEncodingError", "Traceback"):
        assert leak not in body
    assert response.content["error"]["code"] == 500
    assert response.content["error"]["type"] == "api_error"
    assert closed == {"response": True, "client": True}


def test_proxy_preserves_retry_after_on_sanitized_error(proxy, monkeypatch):
    class UpstreamResponse:
        status_code = 429
        headers = httpx.Headers(
            {"Retry-After": "12", "Content-Type": "application/json"}
        )

        async def aread(self):
            return b'{"error": {"message": "boom", "type": "RateLimitError"}}'

        async def aclose(self):
            pass

    class Client:
        def build_request(self, *args, **kwargs):
            return object()

        async def send(self, request, stream=False):
            return UpstreamResponse()

        async def aclose(self):
            pass

    monkeypatch.setattr(proxy, "_wait_for_upstream", lambda: asyncio.sleep(0, True))
    monkeypatch.setattr(proxy.httpx, "AsyncClient", lambda timeout=None: Client())

    response = run(proxy.proxy("v1/chat/completions", FakeRequest()))

    assert response.status_code == 429
    assert response.headers["retry-after"] == "12"
    assert response.content["error"]["type"] == "rate_limit_error"


def test_proxy_translates_upstream_http_errors_to_retryable_503(proxy, monkeypatch):
    class Client:
        def build_request(self, *args, **kwargs):
            return object()

        async def send(self, request, stream=False):
            raise proxy.httpx.ConnectError("not ready")

        async def aclose(self):
            self.closed = True

    monkeypatch.setattr(proxy, "_wait_for_upstream", lambda: asyncio.sleep(0, True))
    monkeypatch.setattr(proxy.httpx, "AsyncClient", lambda timeout=None: Client())

    response = run(proxy.proxy("ready-soon", FakeRequest()))

    assert response.status_code == 503
    assert response.headers["retry-after"] == "2"
    assert "LiteLLM is still starting" in str(response.content)


def test_start_litellm_does_not_spawn_duplicate_running_process(proxy, monkeypatch):
    running = FakeProcess([None])
    proxy._litellm_process = running
    calls = []
    monkeypatch.setattr(
        proxy.subprocess, "Popen", lambda *args, **kwargs: calls.append((args, kwargs))
    )

    proxy._start_litellm()

    assert calls == []
    assert proxy._litellm_process is running


def test_start_litellm_records_oserror_and_clears_previous_error(proxy, monkeypatch):
    proxy._litellm_start_error = "old"
    monkeypatch.setattr(
        proxy.subprocess,
        "Popen",
        lambda *args, **kwargs: (_ for _ in ()).throw(OSError("missing binary")),
    )

    proxy._start_litellm()

    assert "missing binary" in proxy._litellm_start_error


def test_start_litellm_uses_internal_port_and_generated_config(proxy, monkeypatch):
    captured = {}
    process = FakeProcess([None])

    def popen(args, cwd, env):
        captured.update(args=args, cwd=cwd, env=env)
        process.pid = 123
        return process

    monkeypatch.setattr(proxy.subprocess, "Popen", popen)
    proxy._litellm_process = None

    proxy._start_litellm()

    assert captured["args"][:3] == [
        "/app/.venv/bin/litellm",
        "--config",
        "/app/generated_config.yaml",
    ]
    assert captured["args"][-1] == str(proxy.INTERNAL_PORT)
    assert captured["cwd"] == "/app"
    assert captured["env"]["PORT"] == str(proxy.INTERNAL_PORT)
    assert proxy._litellm_start_error is None


def test_shutdown_terminates_running_process(proxy):
    process = FakeProcess([None])
    proxy._litellm_process = process

    run(proxy.stop_litellm())

    assert process.terminated is True
    assert process.waited is True
    assert process.killed is False


def test_shutdown_kills_process_after_timeout(proxy, monkeypatch):
    process = FakeProcess([None])

    def wait(timeout=None):
        raise proxy.subprocess.TimeoutExpired("litellm", timeout)

    process.wait = wait
    proxy._litellm_process = process

    run(proxy.stop_litellm())

    assert process.terminated is True
    assert process.killed is True


@pytest.mark.parametrize(
    "ready_sequence,expected",
    [([True], True), ([False, True], True), ([False, False, False], False)],
)
def test_wait_for_upstream_polls_until_ready_or_timeout(
    proxy, monkeypatch, ready_sequence, expected
):
    sequence = list(ready_sequence)
    monkeypatch.setattr(proxy, "_start_litellm", lambda: None)
    proxy._litellm_process = FakeProcess([None])

    async def ready():
        return sequence.pop(0) if sequence else False

    monkeypatch.setattr(proxy, "_upstream_ready", ready)
    original_sleep = asyncio.sleep
    monkeypatch.setattr(proxy.asyncio, "sleep", lambda delay: original_sleep(0))

    assert run(proxy._wait_for_upstream(timeout=0.01)) is expected


def test_wait_for_upstream_fails_fast_on_start_error(proxy, monkeypatch):
    monkeypatch.setattr(
        proxy, "_start_litellm", lambda: setattr(proxy, "_litellm_start_error", "boom")
    )
    assert run(proxy._wait_for_upstream(timeout=1)) is False


def test_wait_for_upstream_fails_fast_on_exited_process(proxy, monkeypatch):
    monkeypatch.setattr(proxy, "_start_litellm", lambda: None)
    proxy._litellm_process = FakeProcess([1])
    assert run(proxy._wait_for_upstream(timeout=1)) is False
