import asyncio
import base64
import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
import httpx


class DummyRequest:
    def __init__(self, headers=None, app=None):
        self.headers = headers or {}
        self.app = app or SimpleNamespace(state=SimpleNamespace())


class DummySigningKey:
    key = "key"


class DummyJwksClient:
    def get_signing_key_from_jwt(self, token):
        if token == "bad-signing-key":
            import jwt

            raise jwt.PyJWKClientError("bad")
        return DummySigningKey()


class DummySettings:
    openrouter_api_key = "or-key"
    observer_preset = "preset"
    openrouter_base_url = "https://openrouter.test/api/v1"
    openrouter_site_url = "https://parashell.test"
    openrouter_app_name = "Parashell"
    workos_client_id = "client_123"
    workos_audience = "aud"
    workos_issuer = "https://issuer.test"
    prompt_name = "Observer"
    prompt_label = "production"


@pytest.mark.parametrize(
    "name", ["OPENROUTER_API_KEY", "OBSERVER_PRESET", "LANGFUSE_PUBLIC_KEY"]
)
def test_require_env_raises_for_missing_required_env(monkeypatch, fresh_main, name):
    main = fresh_main
    monkeypatch.delenv(name, raising=False)
    with pytest.raises(RuntimeError, match=name):
        main._require_env(name)


@pytest.mark.parametrize("header", [None, "", "Basic token", "Bearer ", "bearer token"])
def test_bearer_token_rejects_missing_or_invalid_authorization(
    monkeypatch, fresh_main, header
):
    main = fresh_main
    headers = {} if header is None else {"authorization": header}
    with pytest.raises(HTTPException) as exc:
        main._bearer_token(DummyRequest(headers))
    assert exc.value.status_code == 401
    assert exc.value.headers["WWW-Authenticate"] == 'Bearer realm="parashell"'


def test_bearer_token_extracts_trimmed_token(monkeypatch, fresh_main):
    main = fresh_main
    assert (
        main._bearer_token(DummyRequest({"authorization": "Bearer token  "})) == "token"
    )


def test_verify_workos_token_rejects_wrong_client(monkeypatch, fresh_main):
    main = fresh_main
    monkeypatch.setattr(
        main.jwt, "decode", lambda *a, **k: {"sub": "user", "client_id": "other"}
    )
    app = SimpleNamespace(state=SimpleNamespace(jwks_client=DummyJwksClient()))
    with pytest.raises(HTTPException) as exc:
        main._verify_workos_token(
            DummyRequest({"authorization": "Bearer ok"}, app), DummySettings()
        )
    assert exc.value.status_code == 401


def test_verify_workos_token_rejects_missing_subject(monkeypatch, fresh_main):
    main = fresh_main
    monkeypatch.setattr(
        main.jwt, "decode", lambda *a, **k: {"sub": "", "client_id": "client_123"}
    )
    app = SimpleNamespace(state=SimpleNamespace(jwks_client=DummyJwksClient()))
    with pytest.raises(HTTPException):
        main._verify_workos_token(
            DummyRequest({"authorization": "Bearer ok"}, app), DummySettings()
        )


def test_verify_workos_token_accepts_valid_claims(monkeypatch, fresh_main):
    main = fresh_main
    claims = {"sub": "user_1", "client_id": "client_123"}
    monkeypatch.setattr(main.jwt, "decode", lambda *a, **k: claims)
    app = SimpleNamespace(state=SimpleNamespace(jwks_client=DummyJwksClient()))
    assert (
        main._verify_workos_token(
            DummyRequest({"authorization": "Bearer ok"}, app), DummySettings()
        )
        == claims
    )


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({}, None),
        ({"usage": None}, None),
        ({"usage": []}, None),
        (
            {"usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3}},
            {"input": 1, "output": 2, "total": 3},
        ),
        ({"usage": {"prompt_tokens": 1}}, {"input": 1, "output": None, "total": None}),
    ],
)
def test_extract_usage(monkeypatch, fresh_main, data, expected):
    main = fresh_main
    assert main._extract_usage(data) == expected


@pytest.mark.parametrize(
    "compiled", ["plain prompt", [{"role": "user", "content": "hi"}]]
)
def test_compile_messages_accepts_string_or_list(monkeypatch, fresh_main, compiled):
    main = fresh_main

    class Prompt:
        def compile(self, **kwargs):
            assert kwargs == {
                "agent_token": "agent",
                "looking_for": "find the box",
                "tool_output": "output",
            }
            return compiled

    client = SimpleNamespace(get_prompt=lambda name, label: Prompt())
    prompt, messages = main._compile_messages(
        client, DummySettings(), "agent", "find the box", "output"
    )
    assert isinstance(prompt, Prompt)
    assert messages == (
        [{"role": "user", "content": compiled}]
        if isinstance(compiled, str)
        else compiled
    )


@pytest.mark.parametrize("compiled", [[], None, 123])
def test_compile_messages_rejects_empty_or_invalid_prompt(
    monkeypatch, fresh_main, compiled
):
    main = fresh_main
    prompt = SimpleNamespace(compile=lambda **kwargs: compiled)
    client = SimpleNamespace(get_prompt=lambda name, label: prompt)
    with pytest.raises(HTTPException) as exc:
        main._compile_messages(
            client, DummySettings(), "agent", "find the box", "output"
        )
    assert exc.value.status_code == 502


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (
            httpx.Response(
                200, json={"choices": [{"message": {"content": "# result"}}]}
            ),
            "# result",
        ),
        (
            httpx.Response(
                200,
                json={"choices": [{"message": {"content": "summary"}}], "usage": {}},
            ),
            "summary",
        ),
    ],
)
def test_run_inference_success(monkeypatch, fresh_main, response, expected):
    main = fresh_main
    requests = []

    async def handler(request):
        requests.append(request)
        return response

    async def call():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await main._run_inference(
                client, DummySettings(), [{"role": "user", "content": "hi"}]
            )

    content, data, truncated = asyncio.run(call())
    assert content == expected
    assert truncated is False
    assert requests[0].url == "https://openrouter.test/api/v1/chat/completions"
    assert json.loads(requests[0].content)["model"] == "@preset/preset"
    assert requests[0].headers["authorization"] == "Bearer or-key"
    assert requests[0].headers["http-referer"] == "https://parashell.test"
    assert requests[0].headers["x-title"] == "Parashell"


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(400, json={"error": "bad"}),
        httpx.Response(200, json={}),
        httpx.Response(200, json={"choices": []}),
        httpx.Response(200, json={"choices": [{"message": {"content": ""}}]}),
        httpx.Response(200, content=b"not-json"),
    ],
)
def test_run_inference_rejects_provider_failures(monkeypatch, fresh_main, response):
    main = fresh_main

    async def handler(request):
        return response

    async def call():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await main._run_inference(client, DummySettings(), [])

    with pytest.raises(HTTPException) as exc:
        asyncio.run(call())
    assert exc.value.status_code == 502


@pytest.mark.parametrize(
    ("response", "expected_content"),
    [
        (
            httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {"content": "partial answer"},
                            "finish_reason": "length",
                        }
                    ]
                },
            ),
            "partial answer",
        ),
        (
            httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": ""}, "finish_reason": "length"}]
                },
            ),
            "",
        ),
        (
            httpx.Response(
                200,
                json={"choices": [{"message": {}, "finish_reason": "length"}]},
            ),
            "",
        ),
    ],
)
def test_run_inference_does_not_502_on_length_stop(
    monkeypatch, fresh_main, response, expected_content
):
    main = fresh_main

    async def handler(request):
        return response

    async def call():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await main._run_inference(client, DummySettings(), [])

    content, _data, truncated = asyncio.run(call())
    assert content == expected_content
    assert truncated is True


class RecordingContext:
    def __init__(self):
        self.trace_updates = []
        self.generation_updates = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def update_trace(self, **kwargs):
        self.trace_updates.append(kwargs)

    def update(self, **kwargs):
        self.generation_updates.append(kwargs)


class RecordingLangfuse:
    def __init__(self, compiled):
        self.compiled = compiled
        self.prompt_requests = []
        self.span = RecordingContext()
        self.generation = RecordingContext()
        self.shutdown_called = False

    def get_prompt(self, name, label):
        self.prompt_requests.append((name, label))
        compiled = self.compiled

        class Prompt:
            def compile(self, **kwargs):
                return compiled(kwargs)

        return Prompt()

    def start_as_current_span(self, name):
        assert name == "observer-observe"
        return self.span

    def start_as_current_generation(self, **kwargs):
        self.generation_kwargs = kwargs
        return self.generation

    def shutdown(self):
        self.shutdown_called = True


def test_observe_pipeline_decodes_validates_infers_traces_and_returns_markdown(
    monkeypatch, fresh_main
):
    main = fresh_main
    encoded = base64.b64encode(b"a very large tool output body").decode()

    def compiled_prompt(kwargs):
        assert kwargs == {
            "agent_token": "agent-token",
            "looking_for": "find the box dimensions",
            "tool_output": "a very large tool output body",
        }
        return [{"role": "user", "content": f"scan {kwargs['tool_output']}"}]

    langfuse = RecordingLangfuse(compiled_prompt)
    settings = DummySettings()
    app = SimpleNamespace(
        state=SimpleNamespace(
            settings=settings, langfuse=langfuse, http_client=object()
        )
    )
    request = DummyRequest({"authorization": "Bearer token"}, app)

    async def fake_inference(http_client, observed_settings, messages):
        assert http_client is app.state.http_client
        assert observed_settings is settings
        assert messages == [
            {"role": "user", "content": "scan a very large tool output body"}
        ]
        return (
            "# Box\n\nThe box is 10x20x30.",
            {"usage": {"prompt_tokens": 3, "completion_tokens": 4, "total_tokens": 7}},
            False,
        )

    monkeypatch.setattr(main, "generate_agent_token", lambda: "agent-token")
    monkeypatch.setattr(
        main,
        "_verify_workos_token",
        lambda req, st: {"sub": "user_123", "client_id": st.workos_client_id},
    )
    monkeypatch.setattr(main, "_run_inference", fake_inference)

    result = asyncio.run(
        main.observe(
            main.ObserveRequest(c=encoded, l="find the box dimensions"), request
        )
    )

    assert result == {"md": "# Box\n\nThe box is 10x20x30."}
    assert langfuse.prompt_requests == [("Observer", "production")]
    assert langfuse.span.trace_updates[0] == {
        "input": {
            "agent_token": "agent-token",
            "looking_for": "find the box dimensions",
            "tool_output": "a very large tool output body",
        },
        "user_id": "user_123",
        "metadata": {
            "agent_token": "agent-token",
            "looking_for": "find the box dimensions",
            "workos_user_id": "user_123",
        },
        "tags": ["observer"],
    }
    assert langfuse.span.trace_updates[-1] == {"output": result}
    assert langfuse.generation_kwargs["model"] == "@preset/preset"
    assert langfuse.generation.generation_updates == [
        {
            "output": "# Box\n\nThe box is 10x20x30.",
            "usage_details": {"input": 3, "output": 4, "total": 7},
        }
    ]


@pytest.mark.parametrize("bad_payload", ["", "not-base64", "////"])
def test_observe_pipeline_rejects_bad_output_payload_before_inference(
    monkeypatch, fresh_main, bad_payload
):
    main = fresh_main
    langfuse = RecordingLangfuse(lambda kwargs: "unused")
    app = SimpleNamespace(
        state=SimpleNamespace(
            settings=DummySettings(), langfuse=langfuse, http_client=object()
        )
    )
    request = DummyRequest({"authorization": "Bearer token"}, app)

    async def should_not_infer(*args, **kwargs):
        raise AssertionError("inference should not run for invalid payloads")

    monkeypatch.setattr(
        main,
        "_verify_workos_token",
        lambda req, st: {"sub": "user_123", "client_id": st.workos_client_id},
    )
    monkeypatch.setattr(main, "_run_inference", should_not_infer)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            main.observe(
                main.ObserveRequest(c=bad_payload or "x", l="find the box now"),
                request,
            )
        )

    assert exc.value.status_code == 400
    assert not langfuse.prompt_requests


@pytest.mark.parametrize("bad_looking_for", ["two words", "Find The Box", "find box."])
def test_observe_pipeline_rejects_bad_looking_for_before_inference(
    monkeypatch, fresh_main, bad_looking_for
):
    main = fresh_main
    langfuse = RecordingLangfuse(lambda kwargs: "unused")
    app = SimpleNamespace(
        state=SimpleNamespace(
            settings=DummySettings(), langfuse=langfuse, http_client=object()
        )
    )
    request = DummyRequest({"authorization": "Bearer token"}, app)

    async def should_not_infer(*args, **kwargs):
        raise AssertionError("inference should not run for invalid lookingFor")

    monkeypatch.setattr(
        main,
        "_verify_workos_token",
        lambda req, st: {"sub": "user_123", "client_id": st.workos_client_id},
    )
    monkeypatch.setattr(main, "_run_inference", should_not_infer)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            main.observe(
                main.ObserveRequest(
                    c=base64.b64encode(b"payload").decode(), l=bad_looking_for
                ),
                request,
            )
        )

    assert exc.value.status_code == 400
    assert not langfuse.prompt_requests


def test_observe_pipeline_rejects_auth_before_decoding(monkeypatch, fresh_main):
    main = fresh_main
    langfuse = RecordingLangfuse(lambda kwargs: "unused")
    app = SimpleNamespace(
        state=SimpleNamespace(
            settings=DummySettings(), langfuse=langfuse, http_client=object()
        )
    )
    request = DummyRequest({}, app)

    def auth_failure(req, st):
        raise main._auth_error("invalid bearer token")

    monkeypatch.setattr(main, "_verify_workos_token", auth_failure)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            main.observe(
                main.ObserveRequest(
                    c=base64.b64encode(b"payload").decode(), l="find the box now"
                ),
                request,
            )
        )

    assert exc.value.status_code == 401
    assert not langfuse.prompt_requests


def test_hostcontrol_document_fetches_with_expected_headers_and_validates_schema(
    monkeypatch, fresh_main
):
    main = fresh_main
    main._hostcontrol_document.cache_clear()
    monkeypatch.setenv("HOSTCONTROL_URL", "https://hostcontrol.test/a.json")
    observed = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            return json.dumps(
                {
                    "schema": 1,
                    "services": {"wos": {"extra_data": {"client_id": "client_123"}}},
                }
            ).encode()

    def fake_urlopen(request, timeout):
        observed["url"] = request.full_url
        observed["timeout"] = timeout
        observed["headers"] = dict(request.header_items())
        return Response()

    monkeypatch.setattr(main, "urlopen", fake_urlopen)

    document = main._hostcontrol_document()

    assert document["schema"] == 1
    assert observed["url"] == "https://hostcontrol.test/a.json"
    assert observed["timeout"] == 10
    assert observed["headers"]["Accept"] == "application/json"
    assert observed["headers"]["User-agent"] == "PS-Observer/0.1.0"
    assert observed["headers"]["X-parashell-d-id"] == "backend-observer"


@pytest.mark.parametrize(
    "document",
    [
        {},
        {"schema": 2, "services": {}},
        {"schema": 1, "services": []},
        {"schema": 1, "services": {}},
        {"schema": 1, "services": {"wos": {}}},
        {"schema": 1, "services": {"wos": {"extra_data": {}}}},
        {"schema": 1, "services": {"wos": {"extra_data": {"client_id": ""}}}},
    ],
)
def test_hostcontrol_workos_client_id_rejects_malformed_documents(
    monkeypatch, fresh_main, document
):
    main = fresh_main
    main._hostcontrol_document.cache_clear()
    main._workos_client_id.cache_clear()
    monkeypatch.setattr(main, "_hostcontrol_document", lambda: document)

    with pytest.raises(RuntimeError):
        main._workos_client_id()


def test_settings_builds_workos_jwks_from_hostcontrol_and_respects_openrouter_overrides(
    monkeypatch, fresh_main
):
    main = fresh_main
    main._workos_client_id.cache_clear()
    monkeypatch.setattr(main, "_workos_client_id", lambda: "client_123")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-key")
    monkeypatch.setenv("OBSERVER_PRESET", "observer-preset")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk")
    monkeypatch.setenv("LANGFUSE_HOST", "https://langfuse.test")
    monkeypatch.setenv("OPENROUTER_BASE_URL", "https://openrouter.test/api/v1/")
    monkeypatch.setenv("OR_SITE_URL", " https://parashell.test ")
    monkeypatch.setenv("OR_APP_NAME", " Observer App ")
    monkeypatch.setenv("OPENROUTER_TIMEOUT_SECONDS", "12.5")
    monkeypatch.setenv("WORKOS_JWT_AUDIENCE", "audience")

    settings = main.Settings()

    assert settings.openrouter_api_key == "or-key"
    assert settings.observer_preset == "observer-preset"
    assert settings.openrouter_base_url == "https://openrouter.test/api/v1"
    assert settings.openrouter_site_url == "https://parashell.test"
    assert settings.openrouter_app_name == "Observer App"
    assert settings.request_timeout_seconds == 12.5
    assert settings.workos_client_id == "client_123"
    assert settings.workos_jwks_url == "https://api.workos.com/sso/jwks/client_123"
    assert settings.workos_audience == "audience"


def test_lifespan_wires_runtime_clients_and_shuts_down(monkeypatch, fresh_main):
    main = fresh_main

    class LangfuseClient:
        def __init__(self):
            self.shutdown_called = False

        def shutdown(self):
            self.shutdown_called = True

    created = {}

    class HttpClient:
        def __init__(self, timeout):
            self.timeout = timeout
            self.closed = False

        async def aclose(self):
            self.closed = True

    class JwksClient:
        def __init__(self, url):
            self.url = url

    def settings_factory():
        settings = DummySettings()
        settings.request_timeout_seconds = 9.5
        settings.workos_jwks_url = "https://jwks.test"
        return settings

    monkeypatch.setattr(main, "Settings", settings_factory)
    monkeypatch.setattr(
        main.httpx,
        "AsyncClient",
        lambda timeout: created.setdefault("http", HttpClient(timeout)),
    )
    monkeypatch.setattr(
        main.jwt, "PyJWKClient", lambda url: created.setdefault("jwks", JwksClient(url))
    )
    monkeypatch.setattr(
        main, "get_client", lambda: created.setdefault("langfuse", LangfuseClient())
    )
    app = SimpleNamespace(state=SimpleNamespace())

    async def run_lifespan():
        async with main.lifespan(app):
            assert app.state.settings.workos_jwks_url == "https://jwks.test"
            assert app.state.http_client.timeout == 9.5
            assert app.state.jwks_client.url == "https://jwks.test"
            assert app.state.langfuse is created["langfuse"]
            assert not app.state.http_client.closed
            assert not app.state.langfuse.shutdown_called

    asyncio.run(run_lifespan())

    assert created["http"].closed
    assert created["langfuse"].shutdown_called


def test_app_registers_health_observe_and_favicon_routes(fresh_main):
    main = fresh_main
    routes = getattr(main.app, "routes", [])
    route_text = repr(routes)

    assert "/healthz" in route_text
    assert "favicon.ico" in route_text
    assert "favicon.png" in route_text
    assert "favicon.svg" in route_text
    paths = [
        (
            route[1]
            if isinstance(route, tuple) and len(route) >= 2
            else getattr(route, "path", None)
        )
        for route in routes
    ]
    assert "/" in paths
