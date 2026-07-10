from __future__ import annotations

import json
import ssl
import sys
import types
import urllib.error
from pathlib import Path

import pytest

from parashell_test_support import AGENT_DIR, REPO_ROOT, load_module_from_path


def load_agent_module(name: str):
    return load_module_from_path(f"{name}_agent_under_test", AGENT_DIR / f"{name}.py")


def _agent_url_cases() -> list[tuple[str, bool, str]]:
    cases: list[tuple[str, bool, str]] = []
    for port in range(40):
        cases.extend(
            [
                (
                    f"localhost:{4000 + port}/agent/{port}/",
                    True,
                    f"http://localhost:{4000 + port}/agent/{port}",
                ),
                (
                    f"LOCALHOST:{5000 + port}/Agent/{port}",
                    True,
                    f"http://LOCALHOST:{5000 + port}/Agent/{port}",
                ),
                (
                    f"127.{port % 256}.{(port * 3) % 256}.{(port * 7) % 256}:{6000 + port}",
                    True,
                    f"http://127.{port % 256}.{(port * 3) % 256}.{(port * 7) % 256}:{6000 + port}",
                ),
                (
                    f"http://127.0.{port % 256}.{(port + 10) % 256}:{7000 + port}/app/",
                    True,
                    f"http://127.0.{port % 256}.{(port + 10) % 256}:{7000 + port}/app",
                ),
                (
                    f"[::1]:{8000 + port}/agent",
                    True,
                    f"http://[::1]:{8000 + port}/agent",
                ),
                (
                    f"https://localhost:{9000 + port}/secure/",
                    True,
                    f"https://localhost:{9000 + port}/secure",
                ),
                (
                    f"10.{port % 256}.{(port * 5) % 256}.{(port * 11) % 256}:{3000 + port}/agent/",
                    False,
                    f"https://10.{port % 256}.{(port * 5) % 256}.{(port * 11) % 256}:{3000 + port}/agent",
                ),
                (
                    f"172.16.{port % 256}.{(port * 13) % 256}:{3100 + port}",
                    False,
                    f"https://172.16.{port % 256}.{(port * 13) % 256}:{3100 + port}",
                ),
                (
                    f"app-{port}.parashell.cloud/agent/",
                    False,
                    f"https://app-{port}.parashell.cloud/agent",
                ),
                (
                    f"agent-{port}.example.test:443/path/{port}/",
                    False,
                    f"https://agent-{port}.example.test:443/path/{port}",
                ),
                (
                    f"https://agent-{port}.parashell.cloud/path/{port}/",
                    False,
                    f"https://agent-{port}.parashell.cloud/path/{port}",
                ),
                (
                    f"http://dev-{port}.parashell.test:5173/",
                    False,
                    f"http://dev-{port}.parashell.test:5173",
                ),
                (
                    f"0.0.0.{port % 256}:{3200 + port}",
                    False,
                    f"https://0.0.0.{port % 256}:{3200 + port}",
                ),
            ]
        )
    assert len(cases) == 520
    assert len({host for host, _, _ in cases}) == len(cases)
    return cases


@pytest.mark.parametrize(
    ("host", "expected_loopback", "expected_service_url"),
    _agent_url_cases(),
    ids=lambda value: str(value).replace("/", "_")[:80],
)
def test_agent_config_url_pipeline_matrix(
    host, expected_loopback, expected_service_url
):
    agent_config = load_agent_module("agent_config")

    assert agent_config.is_loopback_url(host) is expected_loopback
    assert agent_config._service_url(host) == expected_service_url


@pytest.mark.parametrize(
    ("service_id", "host", "discover", "getter"),
    [
        ("elo", "localhost:5173/", "discover_eloader_url", "agent_url"),
        ("app", "dashboard.parashell.cloud/", "discover_webapp_url", "webapp_url"),
    ],
)
def test_agent_config_discovers_caches_and_forces_service_urls(
    monkeypatch, service_id, host, discover, getter
):
    agent_config = load_agent_module("agent_config")
    calls = []

    def fake_fetch_service(observed_service_id, user_agent):
        calls.append((observed_service_id, user_agent))
        return {"host": host if len(calls) == 1 else "127.0.0.1:9999/"}

    monkeypatch.setattr(agent_config.hostcontrol, "fetch_service", fake_fetch_service)

    discover_fn = getattr(agent_config, discover)
    getter_fn = getattr(agent_config, getter)
    first = discover_fn(force=True)
    second = getter_fn()
    forced = discover_fn(force=True)

    assert first == agent_config._service_url(host)
    assert second == first
    assert forced == "http://127.0.0.1:9999"
    assert calls == [
        (service_id, agent_config.user_agent()),
        (service_id, agent_config.user_agent()),
    ]


@pytest.mark.parametrize(
    "service_payload", [{}, {"host": ""}, {"host": None}, {"host": 443}]
)
def test_agent_config_rejects_malformed_hostcontrol_service(
    monkeypatch, service_payload
):
    agent_config = load_agent_module("agent_config")
    monkeypatch.setattr(
        agent_config.hostcontrol, "fetch_service", lambda *_: service_payload
    )

    with pytest.raises(ValueError, match="has no host"):
        agent_config.discover_eloader_url(force=True)


def test_hostcontrol_device_id_is_sha256_and_cached(monkeypatch):
    hostcontrol = load_agent_module("hostcontrol")
    calls = []
    monkeypatch.setattr(
        hostcontrol,
        "_machine_identifier",
        lambda: calls.append("called") or "machine-a",
    )

    first = hostcontrol.device_id()
    second = hostcontrol.device_id()

    assert first == second
    assert len(first) == 64
    assert set(first) <= set("0123456789abcdef")
    assert calls == ["called"]


def test_hostcontrol_fetch_document_success(monkeypatch):
    hostcontrol = load_agent_module("hostcontrol")
    captured = {}

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'{"schema": 1, "services": {"elo": {"host": "localhost"}}}'

    def fake_urlopen(request, timeout, context):
        captured["headers"] = dict(request.header_items())
        captured["timeout"] = timeout
        captured["context"] = context
        return Response()

    monkeypatch.setattr(hostcontrol.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(hostcontrol, "device_id", lambda: "device-123")

    document = hostcontrol.fetch_document("UA/1")

    assert document["schema"] == 1
    assert captured["headers"]["User-agent"] == "UA/1"
    assert captured["headers"]["X-parashell-d-id"] == "device-123"
    assert captured["timeout"] == hostcontrol.HOSTCONTROL_TIMEOUT
    assert isinstance(captured["context"], ssl.SSLContext)


@pytest.mark.parametrize("status", range(100, 600))
def test_hostcontrol_fetch_document_status_code_gate(monkeypatch, status):
    hostcontrol = load_agent_module("hostcontrol")
    monkeypatch.setattr(hostcontrol, "device_id", lambda: "device-123")

    class Response:
        def __enter__(self):
            self.status = status
            return self

        def __exit__(self, *args):
            return False

        def getcode(self):
            return status

        def read(self):
            return b'{"schema": 1, "services": {"elo": {"host": "localhost"}}}'

    monkeypatch.setattr(
        hostcontrol.urllib.request, "urlopen", lambda *_, **__: Response()
    )

    if 200 <= status < 300:
        assert hostcontrol.fetch_document("UA/1")["schema"] == 1
        assert hostcontrol.is_killed() is False
    else:
        with pytest.raises(
            hostcontrol.HostControlError,
            match=f"HostControl returned status {status}",
        ):
            hostcontrol.fetch_document("UA/1")
        assert hostcontrol.is_killed() is True


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (b"not-json", "invalid JSON"),
        (b"[]", "unexpected HostControl schema"),
        (b'{"schema": 2}', "unexpected HostControl schema"),
    ],
)
def test_hostcontrol_fetch_document_invalid_documents_kill_access(
    monkeypatch, body, message
):
    hostcontrol = load_agent_module("hostcontrol")
    monkeypatch.setattr(hostcontrol, "device_id", lambda: "device-123")

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return body

    monkeypatch.setattr(
        hostcontrol.urllib.request, "urlopen", lambda *_, **__: Response()
    )

    with pytest.raises(hostcontrol.HostControlError, match=message):
        hostcontrol.fetch_document("UA/1")
    assert hostcontrol.is_killed() is True


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (urllib.error.URLError("dns"), "HostControl is unreachable"),
        (
            urllib.error.HTTPError("url", 503, "unavailable", {}, None),
            "HostControl returned status 503",
        ),
    ],
)
def test_hostcontrol_fetch_document_network_failures_kill_access(
    monkeypatch, error, message
):
    hostcontrol = load_agent_module("hostcontrol")
    monkeypatch.setattr(hostcontrol, "device_id", lambda: "device-123")

    def fake_urlopen(*args, **kwargs):
        raise error

    monkeypatch.setattr(hostcontrol.urllib.request, "urlopen", fake_urlopen)

    with pytest.raises(hostcontrol.HostControlError, match=message):
        hostcontrol.fetch_document("UA/1")
    assert hostcontrol.is_killed() is True


def test_hostcontrol_kill_callbacks_run_once_and_late_callbacks_run_immediately():
    hostcontrol = load_agent_module("hostcontrol")
    events = []

    hostcontrol.register_kill(lambda: events.append("first"))
    hostcontrol.register_kill(lambda: events.append("second"))
    hostcontrol._kill()
    hostcontrol._kill()
    hostcontrol.register_kill(lambda: events.append("late"))

    assert events == ["first", "second", "late"]
    assert hostcontrol.is_killed() is True


@pytest.mark.parametrize(
    ("document", "service_id", "message"),
    [
        ({"schema": 1}, "elo", "missing services"),
        ({"schema": 1, "services": []}, "elo", "missing services"),
        ({"schema": 1, "services": {}}, "elo", "has no service elo"),
        ({"schema": 1, "services": {"elo": []}}, "elo", "has no service elo"),
    ],
)
def test_hostcontrol_fetch_service_validates_document_shape(
    monkeypatch, document, service_id, message
):
    hostcontrol = load_agent_module("hostcontrol")
    monkeypatch.setattr(hostcontrol, "fetch_document", lambda user_agent: document)

    with pytest.raises(hostcontrol.HostControlError, match=message):
        hostcontrol.fetch_service(service_id, "UA/1")


def test_hostcontrol_fetch_service_returns_matching_service(monkeypatch):
    hostcontrol = load_agent_module("hostcontrol")
    monkeypatch.setattr(
        hostcontrol,
        "fetch_document",
        lambda user_agent: {"schema": 1, "services": {"elo": {"host": "localhost"}}},
    )

    assert hostcontrol.fetch_service("elo", "UA/1") == {"host": "localhost"}


def test_ags_sanitizes_auth_payload_recursively():
    ags = load_agent_module("ags")
    payload = {
        "accessToken": "kept-public-shape",
        "refreshToken": "secret",
        "nested": [{"token": "secret", "email": "user@example.test"}],
    }

    sanitized = ags._sanitize_auth_payload(payload)

    assert sanitized == {
        "accessToken": "kept-public-shape",
        "nested": [{"email": "user@example.test"}],
    }


def test_ags_auth_poller_serializes_payload_and_handles_bad_payloads():
    ags = load_agent_module("ags")
    bridge = ags.AgentAuthBridge()
    values = iter(
        [
            {"user": {"email": "user@example.test"}, "refresh_token": "secret"},
            {"bad": object()},
        ]
    )

    def _stop_wait(seconds):
        raise StopIteration

    poller = ags._AuthPoller(bridge, lambda: next(values))
    poller._stop = types.SimpleNamespace(
        is_set=lambda: False,
        wait=_stop_wait,
    )

    with pytest.raises(StopIteration):
        poller._run()

    assert json.loads(bridge.current()) == {"user": {"email": "user@example.test"}}


def test_initgui_resolves_bridge_from_sibling_or_freecad_mod_paths(
    monkeypatch, tmp_path
):
    init_gui = load_agent_module("InitGui")
    sibling_root = tmp_path / "modules" / "src"
    sibling_bridge = sibling_root / "Bridge"
    sibling_bridge.mkdir(parents=True)
    (sibling_bridge / "bridge.py").write_text("# bridge", encoding="utf-8")
    monkeypatch.setattr(init_gui, "_module_root", lambda: str(sibling_root))

    assert Path(init_gui._resolve_bridge_dir()) == sibling_bridge

    (sibling_bridge / "bridge.py").unlink()
    app_data_bridge = tmp_path / "app-data" / "Mod" / "bridge"
    app_data_bridge.mkdir(parents=True)
    (app_data_bridge / "bridge.cpython-311-x86_64-linux-gnu.so").write_bytes(b"")
    monkeypatch.setattr(
        init_gui.FreeCAD, "getUserAppDataDir", lambda: str(tmp_path / "app-data")
    )

    assert Path(init_gui._resolve_bridge_dir()) == app_data_bridge


def test_initgui_auth_provider_returns_session_shape_and_captures_failures(monkeypatch):
    init_gui = load_agent_module("InitGui")
    auth_core = types.SimpleNamespace(
        is_signed_in=lambda: True,
        valid_access_token=lambda: "access-token",
        current_session=lambda: {
            "user": {
                "sub": "user_123",
                "email": "user@example.test",
                "name": "Example User",
                "profile_picture_url": "https://example.test/p.png",
            }
        },
    )
    monkeypatch.setattr(init_gui, "_resolve_auth_core", lambda: auth_core)

    payload = init_gui._build_auth_provider()()

    assert payload == {
        "accessToken": "access-token",
        "user": {
            "sub": "user_123",
            "email": "user@example.test",
            "name": "Example User",
            "profilePictureUrl": "https://example.test/p.png",
        },
    }

    captured = []
    monkeypatch.setattr(
        init_gui,
        "_resolve_auth_core",
        lambda: (_ for _ in ()).throw(RuntimeError("boom")),
    )
    monkeypatch.setattr(
        init_gui.parashell_telemetry, "capture_exception", captured.append
    )

    assert init_gui._build_auth_provider()() is None
    assert isinstance(captured[0], RuntimeError)


def test_initgui_account_url_provider_logs_and_falls_back_on_failure(monkeypatch):
    init_gui = load_agent_module("InitGui")
    errors = []
    captured = []
    monkeypatch.setattr(
        init_gui.agent_config,
        "webapp_url",
        lambda: (_ for _ in ()).throw(RuntimeError("down")),
    )
    monkeypatch.setattr(init_gui.FreeCAD.Console, "PrintError", errors.append)
    monkeypatch.setattr(
        init_gui.parashell_telemetry, "capture_exception", captured.append
    )

    assert init_gui._build_account_url_provider()() == ""
    assert "failed to resolve webapp URL" in errors[0]
    assert isinstance(captured[0], RuntimeError)


def test_telemetry_environment_consent_and_release(monkeypatch):
    telemetry = load_agent_module("parashell_telemetry")

    monkeypatch.setenv(telemetry.TELEMETRY_ENV_VAR, "off")
    assert telemetry.telemetry_enabled() is False
    monkeypatch.setenv(telemetry.TELEMETRY_ENV_VAR, "true")
    assert telemetry.telemetry_enabled() is True
    monkeypatch.setenv(telemetry.TELEMETRY_ENVIRONMENT_VAR, " staging ")
    assert telemetry._environment_name() == "staging"
    assert telemetry._release_name().startswith("parashell")


def test_telemetry_install_disabled_does_not_import_sentry(monkeypatch):
    telemetry = load_agent_module("parashell_telemetry")
    monkeypatch.setattr(telemetry, "telemetry_enabled", lambda: False)

    assert telemetry.install("Agent") is False
    assert telemetry._initialized is True
    assert telemetry._enabled is False


def test_telemetry_emit_tags_are_isolated(monkeypatch):
    telemetry = load_agent_module("parashell_telemetry")
    telemetry._enabled = True
    scopes = []
    captured = []

    class Scope:
        def __enter__(self):
            scopes.append(self)
            self.tags = {}
            return self

        def __exit__(self, *args):
            return False

        def set_tag(self, key, value):
            self.tags[key] = value

    sentry = types.SimpleNamespace(
        push_scope=lambda: Scope(),
        capture_message=lambda message, level="error": captured.append(
            (message, level)
        ),
    )
    monkeypatch.setitem(sys.modules, "sentry_sdk", sentry)

    telemetry.capture_message("hello", level="warning", component="agent")

    assert captured == [("hello", "warning")]
    assert scopes[0].tags == {"component": "agent"}


def test_agent_core_static_javascript_contracts():
    agent_core = load_agent_module("agent_core")

    bootstrap = agent_core._channel_bootstrap_js()
    scrollbar = agent_core._scrollbar_hidden_css_js()

    for fragment in ("parashellAuth", "parashellAccount", "window.mcp", "notifyReady"):
        assert fragment in bootstrap
    assert "setInterval(pollAuth, 2000)" in bootstrap
    assert "scrollbar-width: none" in scrollbar
    assert "parashell-agent-hide-scrollbars" in scrollbar


def test_agent_workflow_runs_pipeline_only_for_agent_related_changes():
    workflow = (
        REPO_ROOT / ".github" / "workflows" / "parashell-modules-tests.yml"
    ).read_text(encoding="utf-8")

    assert "pull_request:" in workflow
    assert "push:" in workflow
    assert '"modules/src/agent/**"' in workflow
    assert '"tests/**"' in workflow
    assert '".github/workflows/parashell-modules-tests.yml"' in workflow
    assert "python -m compileall -q modules/src tests" in workflow
    assert "python -m pytest tests -q --strict-markers --strict-config" in workflow
    assert "ruff check --select E9,F63,F7 modules/src tests" in workflow
    assert "bandit -q -r modules/src -lll -iii -x '*/node_modules/*'" in workflow
