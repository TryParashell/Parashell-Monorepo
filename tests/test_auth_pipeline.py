from __future__ import annotations

import base64
import importlib
import json
import os
import sys
import types
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest

from parashell_test_support import AUTH_DIR, MODULE_SOURCE, REPO_ROOT

AUTH_SOURCE = MODULE_SOURCE / "auth"
AUTH_CYT = REPO_ROOT / "modules" / "cyt" / "auth"
AUTH_PYTHON_FILES = sorted(AUTH_SOURCE.glob("*.py"))
AUTH_REQUIRED_PYTHON = {
    "Init.py",
    "InitGui.py",
    "__init__.py",
    "aqs.py",
    "auth_config.py",
    "auth_core.py",
    "hostcontrol.py",
    "parashell_telemetry.py",
}
AUTH_ICON_FILES = [
    "AuthModFail.ico",
    "AuthModGeneral.ico",
    "AuthModInProgress.ico",
    "AuthModSuccess.ico",
]
AUTH_COMPILED_STEMS = [
    "__init__",
    "_auth_init",
    "_auth_initgui",
    "auth_config",
    "auth_core",
    "hostcontrol",
    "parashell_telemetry",
]
AUTH_COMPILED_SUFFIXES = [
    ".cp311-win_amd64.pyd",
    ".cpython-311-darwin.so",
    ".cpython-311-x86_64-linux-gnu.so",
]


def _fresh_auth_config(monkeypatch: pytest.MonkeyPatch):
    sys.path.insert(0, str(AUTH_DIR))
    sys.modules.pop("auth_config", None)
    module = importlib.import_module("auth_config")
    services = {
        "wos": {
            "host": "auth.parashell.test/",
            "extra_data": {
                "client_id": "client_test",
                "api_base": "https://api.parashell.test/root/",
                "authorize_path": "/authorize",
                "authenticate_path": "/authenticate",
                "loopback_host": "127.0.0.1",
                "callback_path": "/callback",
            },
        },
        "app": {
            "host": "localhost:3000/",
            "extra_data": {
                "mecontrol_path": "/api/mecontrol",
                "setup_path": "/setup",
            },
        },
    }
    calls: list[tuple[str, str]] = []

    def fetch_service(service_id: str, user_agent: str) -> dict:
        calls.append((service_id, user_agent))
        return services[service_id]

    monkeypatch.setattr(module.hostcontrol, "fetch_service", fetch_service)
    module._resolved_domain = None
    module._resolved_app_domain = None
    module._resolved_client_id = None
    module._service_cache.clear()
    return module, services, calls


def _fresh_auth_core(monkeypatch: pytest.MonkeyPatch):
    config, services, calls = _fresh_auth_config(monkeypatch)
    sys.modules["auth_config"] = config
    sys.modules.pop("auth_core", None)
    core = importlib.import_module("auth_core")
    return core, config, services, calls


def _jwt(claims: object) -> str:
    payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    return "header." + payload + ".signature"


def _mask_segment_reference(segment: str) -> str:
    if not segment:
        return ""
    if len(segment) == 1:
        return segment
    return segment[0] + "*" * (len(segment) - 1)


def _mask_email_reference(email: str) -> str:
    if not email or "@" not in email:
        return _mask_segment_reference(email or "")
    local, _, domain = email.rpartition("@")
    if "." in domain:
        name, _, tld = domain.rpartition(".")
        masked_domain = _mask_segment_reference(name) + "." + tld
    else:
        masked_domain = _mask_segment_reference(domain)
    return _mask_segment_reference(local) + "@" + masked_domain


class _FakeResponse:
    def __init__(self, payload: object) -> None:
        self._body = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self._body


@pytest.mark.parametrize("source_file", AUTH_PYTHON_FILES, ids=lambda p: p.name)
def test_auth_source_files_compile(source_file: Path) -> None:
    compile(source_file.read_text(encoding="utf-8"), str(source_file), "exec")


@pytest.mark.parametrize("name", sorted(AUTH_REQUIRED_PYTHON))
def test_auth_required_python_modules_exist(name: str) -> None:
    assert (AUTH_SOURCE / name).is_file()


@pytest.mark.parametrize("name", AUTH_ICON_FILES)
def test_auth_source_icons_exist_and_are_nonempty(name: str) -> None:
    path = AUTH_SOURCE / "data" / name
    assert path.is_file()
    assert path.stat().st_size > 0


@pytest.mark.parametrize("name", AUTH_ICON_FILES)
def test_auth_cyt_icons_exist_and_are_nonempty(name: str) -> None:
    path = AUTH_CYT / "data" / name
    assert path.is_file()
    assert path.stat().st_size > 0


@pytest.mark.parametrize("stem", AUTH_COMPILED_STEMS)
@pytest.mark.parametrize("suffix", AUTH_COMPILED_SUFFIXES)
def test_auth_cyt_contains_compiled_artifact_matrix(stem: str, suffix: str) -> None:
    assert (AUTH_CYT / f"{stem}{suffix}").is_file()


@pytest.mark.parametrize(
    "state,expected",
    [
        ("general", "AuthModGeneral.ico"),
        ("in_progress", "AuthModInProgress.ico"),
        ("success", "AuthModSuccess.ico"),
        ("fail", "AuthModFail.ico"),
    ],
)
def test_status_icon_name_maps_known_states(
    monkeypatch: pytest.MonkeyPatch, state: str, expected: str
) -> None:
    config, _, _ = _fresh_auth_config(monkeypatch)
    assert config.status_icon_name(state) == expected


UNKNOWN_STATUS_STATES = [
    "",
    "unknown",
    "SUCCESS",
    "failure",
    "progress",
    " general ",
    *[f"unknown_status_{index}" for index in range(64)],
]


@pytest.mark.parametrize("state", UNKNOWN_STATUS_STATES)
def test_status_icon_name_falls_back_to_general(
    monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    config, _, _ = _fresh_auth_config(monkeypatch)
    assert config.status_icon_name(state) == "AuthModGeneral.ico"


MASK_EMAIL_CASES = [
    "",
    "a",
    "ab",
    "abc",
    "person@example.com",
    "p@example.com",
    "person@example",
    "first.last@sub.example.co",
    "no-at-symbol",
    "two@@example.com",
    *[f"user{index}@tenant{index}.example" for index in range(125)],
]


@pytest.mark.parametrize("email", MASK_EMAIL_CASES)
def test_mask_email_cases(monkeypatch: pytest.MonkeyPatch, email: str) -> None:
    config, _, _ = _fresh_auth_config(monkeypatch)
    assert config.mask_email(email) == _mask_email_reference(email)
    if "@" in email and email:
        assert "@" in config.mask_email(email)


LOOPBACK_HOSTS = [
    "localhost",
    "localhost:3000",
    "127.0.0.1",
    "127.0.0.1:8080",
    "127.0.0.2",
    "127.1.2.3",
    "localhost/local",
]
NON_LOOPBACK_HOSTS = [
    "parashell.cloud",
    "example.com:443",
    "10.0.0.7",
    "8.8.8.8",
    "auth.parashell.test",
    "192.168.1.10:5000",
]


@pytest.mark.parametrize("host", LOOPBACK_HOSTS)
def test_loopback_host_detection(monkeypatch: pytest.MonkeyPatch, host: str) -> None:
    config, _, _ = _fresh_auth_config(monkeypatch)
    assert config._is_loopback_host(host) is True


@pytest.mark.parametrize("host", NON_LOOPBACK_HOSTS)
def test_non_loopback_host_detection(monkeypatch: pytest.MonkeyPatch, host: str) -> None:
    config, _, _ = _fresh_auth_config(monkeypatch)
    assert config._is_loopback_host(host) is False


@pytest.mark.parametrize(
    "platform_name,os_name,env,expected_suffix",
    [
        ("darwin", "posix", {}, "Library/Application Support/PARA/auth.json"),
        ("linux", "posix", {"XDG_CONFIG_HOME": "/tmp/xdg"}, "/tmp/xdg/PARA/auth.json"),
        ("linux", "posix", {}, ".config/PARA/auth.json"),
        (
            "win32",
            "nt",
            {"APPDATA": "C:/Users/Test/AppData/Roaming"},
            "C:/Users/Test/AppData/Roaming/PARA/auth.json",
        ),
    ],
)
def test_auth_file_path_platform_resolution(
    monkeypatch: pytest.MonkeyPatch,
    platform_name: str,
    os_name: str,
    env: dict[str, str],
    expected_suffix: str,
) -> None:
    config, _, _ = _fresh_auth_config(monkeypatch)
    monkeypatch.setattr(config.sys, "platform", platform_name)
    monkeypatch.setattr(config.os, "name", os_name)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("APPDATA", raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    assert config.auth_file_path().replace(os.sep, "/").endswith(
        expected_suffix.replace("\\", "/")
    )


VALID_CLAIM_SETS = [
    {"sub": f"user_{index}", "email": f"user{index}@example.com", "exp": 2_000 + index}
    for index in range(120)
]


@pytest.mark.parametrize("claims", VALID_CLAIM_SETS)
def test_decode_jwt_claims_accepts_valid_claim_sets(
    monkeypatch: pytest.MonkeyPatch, claims: dict
) -> None:
    core, _, _, _ = _fresh_auth_core(monkeypatch)
    assert core.decode_jwt_claims(_jwt(claims)) == claims


INVALID_TOKENS = [
    "",
    "malformed",
    "one.two",
    "a.invalid!.c",
    _jwt(["not", "dict"]),
    *[f"header.{segment}.signature" for segment in ("!", "***", "not-json", "====")],
]


@pytest.mark.parametrize("token", INVALID_TOKENS)
def test_decode_jwt_claims_rejects_invalid_payloads(
    monkeypatch: pytest.MonkeyPatch, token: str
) -> None:
    core, _, _, _ = _fresh_auth_core(monkeypatch)
    assert core.decode_jwt_claims(token) == {}


@pytest.mark.parametrize("expires_in", [1, 2, 5, 10, 30, 60, 120, 300, 900, 3600])
def test_build_session_uses_response_expiry(
    monkeypatch: pytest.MonkeyPatch, expires_in: int
) -> None:
    core, _, _, _ = _fresh_auth_core(monkeypatch)
    monkeypatch.setattr(core.time, "time", lambda: 1000)
    session = core.build_session(
        {"access_token": "token", "refresh_token": "refresh", "expires_in": expires_in}
    )
    assert session["access_token_expires_at"] == 1000 + expires_in


SESSION_RESPONSES = [
    {"access_token": _jwt({"sub": f"sub_{index}", "exp": 2_000 + index}), "refresh_token": f"refresh_{index}"}
    for index in range(80)
]


@pytest.mark.parametrize("response", SESSION_RESPONSES)
def test_build_session_fills_defaults_and_sub_from_access_token(
    monkeypatch: pytest.MonkeyPatch, response: dict
) -> None:
    core, _, _, _ = _fresh_auth_core(monkeypatch)
    monkeypatch.setattr(core.time, "time", lambda: 1000)
    session = core.build_session(response)
    assert session["version"] == 1
    assert session["client_id"] == "client_test"
    assert session["token_type"] == "Bearer"
    assert session["refresh_token"] == response["refresh_token"]
    assert session["user"]["sub"] == core.decode_jwt_claims(response["access_token"])["sub"]


TOKEN_VALIDITY_CASES = [
    ({"access_token": f"token_{index}", "access_token_expires_at": 10_000 + index}, f"token_{index}")
    for index in range(75)
] + [
    ({"access_token": "", "access_token_expires_at": 10_000}, None),
    ({"access_token": "expired", "access_token_expires_at": 1_001}, None),
]


@pytest.mark.parametrize("session,expected", TOKEN_VALIDITY_CASES)
def test_token_if_valid_respects_access_token_leeway(
    monkeypatch: pytest.MonkeyPatch, session: dict, expected: str | None
) -> None:
    core, _, _, _ = _fresh_auth_core(monkeypatch)
    monkeypatch.setattr(core.time, "time", lambda: 1000)
    assert core._token_if_valid(session) == expected


def test_auth_config_fetches_and_caches_services(monkeypatch: pytest.MonkeyPatch) -> None:
    config, _, calls = _fresh_auth_config(monkeypatch)
    assert config.client_id() == "client_test"
    assert config.client_id() == "client_test"
    assert config.authkit_domain() == "auth.parashell.test"
    assert config.api_base() == "https://api.parashell.test/root"
    assert calls.count(("wos", "PS-Auth/0.1.0")) == 1
    assert config.client_id(force=True) == "client_test"
    assert calls.count(("wos", "PS-Auth/0.1.0")) == 2


def test_auth_config_rejects_malformed_services(monkeypatch: pytest.MonkeyPatch) -> None:
    config, services, _ = _fresh_auth_config(monkeypatch)
    services["wos"].pop("host")
    with pytest.raises(ValueError, match="has no host"):
        config.authkit_domain(force=True)
    services["wos"]["host"] = "auth.test"
    services["wos"]["extra_data"] = None
    with pytest.raises(ValueError, match="has no extra_data"):
        config.client_id(force=True)
    services["wos"]["extra_data"] = {}
    with pytest.raises(ValueError, match="has no client_id"):
        config.client_id(force=True)


def test_app_urls_choose_loopback_http_and_remote_https(monkeypatch: pytest.MonkeyPatch) -> None:
    config, services, _ = _fresh_auth_config(monkeypatch)
    assert config.app_base_url() == "http://localhost:3000"
    assert config.mecontrol_url() == "http://localhost:3000/api/mecontrol"
    assert config.app_setup_url() == "http://localhost:3000/setup"
    services["app"]["host"] = "app.parashell.test"
    assert config.app_domain(force=True) == "app.parashell.test"
    assert config.app_base_url() == "https://app.parashell.test"


def test_pkce_generates_urlsafe_verifier_and_matching_challenge(monkeypatch: pytest.MonkeyPatch) -> None:
    core, _, _, _ = _fresh_auth_core(monkeypatch)
    verifier, challenge = core.generate_pkce()
    assert len(verifier) >= 43
    assert len(challenge) >= 43
    assert verifier != challenge
    allowed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")
    assert set(verifier) <= allowed
    assert set(challenge) <= allowed


def test_login_flow_authorize_url_contains_required_oauth_pkce_parameters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    core, _, _, _ = _fresh_auth_core(monkeypatch)
    flow = core.LoginFlow()
    try:
        parsed = urlsplit(flow.authorize_url())
        params = parse_qs(parsed.query)
        assert parsed.scheme == "https"
        assert parsed.netloc == "api.parashell.test"
        assert params["client_id"] == ["client_test"]
        assert params["response_type"] == ["code"]
        assert params["provider"] == ["authkit"]
        assert params["code_challenge_method"] == ["S256"]
        assert params["redirect_uri"] == [flow.redirect_uri]
        assert params["state"] == [flow._state]
    finally:
        flow.close()


def test_login_flow_callback_server_accepts_code_and_updates_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    core, config, _, _ = _fresh_auth_core(monkeypatch)
    flow = core.LoginFlow()
    try:
        query = urlencode({"code": "auth_code", "state": flow._state})
        with urllib.request.urlopen(f"{flow.redirect_uri}?{query}", timeout=5) as response:
            body = response.read().decode("utf-8")
        assert "Authentication Successful" in body
        assert flow.poll_for_code() == "auth_code"
        flow.set_state(config.STATUS_SUCCESS)
        base = flow.redirect_uri.removesuffix(config.callback_path())
        with urllib.request.urlopen(base + config.STATUS_PATH, timeout=5) as response:
            assert json.loads(response.read().decode("utf-8")) == {"state": "success"}
    finally:
        flow.close()


def test_login_flow_validation_rejects_error_state_mismatch_and_missing_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    core, _, _, _ = _fresh_auth_core(monkeypatch)
    flow = core.LoginFlow()
    try:
        with pytest.raises(core.AuthError, match="denied"):
            flow._validate({"error": "access_denied", "error_description": "denied"})
        with pytest.raises(core.AuthError, match="State mismatch"):
            flow._validate({"state": "wrong", "code": "auth_code"})
        with pytest.raises(core.AuthError, match="No authorization code"):
            flow._validate({"state": flow._state})
    finally:
        flow.close()


def test_authenticate_posts_json_and_builds_auth_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    core, _, _, _ = _fresh_auth_core(monkeypatch)
    requests: list[urllib.request.Request] = []

    def urlopen_success(request, timeout=None, context=None):
        requests.append(request)
        assert timeout == 30.0
        assert context is not None
        assert json.loads(request.data.decode("utf-8")) == {"grant_type": "test"}
        assert request.headers["User-agent"] == "PS-Auth/0.1.0"
        return _FakeResponse({"access_token": "access", "refresh_token": "refresh"})

    monkeypatch.setattr(core.urllib.request, "urlopen", urlopen_success)
    assert core._authenticate({"grant_type": "test"})["access_token"] == "access"
    assert requests[0].full_url == "https://api.parashell.test/root/authenticate"

    def urlopen_invalid(*args, **kwargs):
        return _FakeResponse({"missing": "token"})

    monkeypatch.setattr(core.urllib.request, "urlopen", urlopen_invalid)
    with pytest.raises(core.AuthError, match="did not contain an access token"):
        core._authenticate({"grant_type": "test"})

    def urlopen_unreachable(*args, **kwargs):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(core.urllib.request, "urlopen", urlopen_unreachable)
    with pytest.raises(core.AuthError, match="Could not reach"):
        core._authenticate({"grant_type": "test"})


def test_refresh_session_preserves_existing_refresh_token_and_user_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    core, _, _, _ = _fresh_auth_core(monkeypatch)
    monkeypatch.setattr(core.time, "time", lambda: 1000)
    captured_fields: list[dict] = []

    def fake_authenticate(fields: dict) -> dict:
        captured_fields.append(fields)
        return {"access_token": _jwt({"sub": "new_sub", "exp": 2000})}

    monkeypatch.setattr(core, "_authenticate", fake_authenticate)
    session = {"refresh_token": "old_refresh", "user": {"email": "old@example.com"}}
    refreshed = core.refresh_session(session)
    assert captured_fields == [
        {"grant_type": "refresh_token", "client_id": "client_test", "refresh_token": "old_refresh"}
    ]
    assert refreshed["refresh_token"] == "old_refresh"
    assert refreshed["user"] == {"email": "old@example.com"}


def test_valid_access_token_refreshes_expired_session_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    core, _, _, _ = _fresh_auth_core(monkeypatch)
    path = tmp_path / "auth.json"
    token_store = core.TokenStore(str(path))
    token_store.save(
        {"refresh_token": "refresh", "access_token": "expired", "access_token_expires_at": 1001}
    )
    monkeypatch.setattr(core, "_store", token_store)
    monkeypatch.setattr(core.time, "time", lambda: 1000)
    refresh_calls: list[dict] = []

    def fake_refresh(session: dict) -> dict:
        refresh_calls.append(session)
        return {
            "refresh_token": "refresh",
            "access_token": "fresh",
            "access_token_expires_at": 2000,
        }

    monkeypatch.setattr(core, "refresh_session", fake_refresh)
    assert core.valid_access_token() == "fresh"
    assert core.valid_access_token() == "fresh"
    assert len(refresh_calls) == 1


def test_current_user_sign_out_and_update_mecontrol_round_trip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    core, _, _, _ = _fresh_auth_core(monkeypatch)
    token_store = core.TokenStore(str(tmp_path / "auth.json"))
    monkeypatch.setattr(core, "_store", token_store)
    session = {
        "refresh_token": "refresh",
        "access_token": "access",
        "user": {"email": "p@example.com", "name": "Original"},
    }
    token_store.save(session)
    assert core.is_signed_in() is True
    assert core.current_user() == session["user"]
    updated = core.update_mecontrol({"account": {"name": "Renamed"}})
    assert updated is not None
    assert updated["user"]["name"] == "Renamed"
    assert token_store.load()["mecontrol"]["account"]["name"] == "Renamed"
    core.sign_out()
    assert core.current_session() is None
    assert core.is_signed_in() is False
    assert core.update_mecontrol({"account": {"name": "Nobody"}}) is None
    assert core.update_mecontrol("not a dict") is None


def test_fetch_mecontrol_uses_bearer_auth_and_returns_dict(monkeypatch: pytest.MonkeyPatch) -> None:
    core, _, _, _ = _fresh_auth_core(monkeypatch)

    def urlopen_success(request, timeout=None, context=None):
        assert request.full_url == "http://localhost:3000/api/mecontrol"
        assert request.headers["Authorization"] == "Bearer access_token"
        assert request.headers["User-agent"] == "PS-Auth/0.1.0"
        return _FakeResponse({"account": {"name": "Parashell"}})

    monkeypatch.setattr(core.urllib.request, "urlopen", urlopen_success)
    assert core.fetch_mecontrol("access_token") == {"account": {"name": "Parashell"}}

    def urlopen_list(*args, **kwargs):
        return _FakeResponse(["not", "a", "dict"])

    monkeypatch.setattr(core.urllib.request, "urlopen", urlopen_list)
    assert core.fetch_mecontrol("access_token") == {}


def test_token_store_load_ignores_missing_invalid_and_refreshless_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    core, _, _, _ = _fresh_auth_core(monkeypatch)
    path = tmp_path / "auth.json"
    store = core.TokenStore(str(path))
    assert store.load() is None
    path.write_text("not json", encoding="utf-8")
    assert store.load() is None
    path.write_text(json.dumps({"access_token": "missing refresh"}), encoding="utf-8")
    assert store.load() is None


def test_token_store_save_load_and_clear_round_trip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    core, _, _, _ = _fresh_auth_core(monkeypatch)
    path = tmp_path / "nested" / "auth.json"
    store = core.TokenStore(str(path))
    session = {
        "refresh_token": "refresh",
        "access_token": "access",
        "user": {"email": "p@example.com"},
    }
    store.save(session)
    assert store.path == str(path)
    assert store.load() == session
    store.clear()
    assert store.load() is None


class _DummySignal:
    def __init__(self, *args: object) -> None:
        self._callbacks: list[object] = []

    def connect(self, callback) -> None:
        self._callbacks.append(callback)

    def emit(self, value) -> None:
        for callback in list(self._callbacks):
            callback(value)


class _DummyTimer:
    single_shots: list[tuple[int, object]] = []

    def __init__(self, *args: object) -> None:
        self.timeout = _DummySignal()
        self.interval = None
        self.single_shot = False
        self.active = False
        self.deleted = False

    @classmethod
    def singleShot(cls, delay: int, callback) -> None:
        cls.single_shots.append((delay, callback))

    def setInterval(self, interval: int) -> None:
        self.interval = interval

    def setSingleShot(self, value: bool) -> None:
        self.single_shot = value

    def start(self, interval: int | None = None) -> None:
        if interval is not None:
            self.interval = interval
        self.active = True

    def stop(self) -> None:
        self.active = False

    def isActive(self) -> bool:
        return self.active

    def deleteLater(self) -> None:
        self.deleted = True


class _DummyWidget:
    def __init__(self, *args: object) -> None:
        self.object_name = ""
        self.deleted = False
        self.cursor = None

    def setObjectName(self, name: str) -> None:
        self.object_name = name

    def setCursor(self, cursor) -> None:
        self.cursor = cursor

    def deleteLater(self) -> None:
        self.deleted = True


class _DummyButton(_DummyWidget):
    def __init__(self, *args: object) -> None:
        super().__init__(*args)
        self.clicked = _DummySignal()
        self.text = ""
        self.tooltip = ""
        self.enabled = None
        self.auto_raise = None
        self.tool_style = None
        self.stylesheet = ""

    def setAutoRaise(self, value: bool) -> None:
        self.auto_raise = value

    def setToolButtonStyle(self, style) -> None:
        self.tool_style = style

    def setText(self, value: str) -> None:
        self.text = value

    def setToolTip(self, value: str) -> None:
        self.tooltip = value

    def setEnabled(self, value: bool) -> None:
        self.enabled = value

    def setStyleSheet(self, value: str) -> None:
        self.stylesheet = value


class _DummyAnimation:
    def __init__(self, *args: object) -> None:
        self.valueChanged = _DummySignal()
        self.started = False
        self.stopped = False
        self.duration = None
        self.loop_count = None

    def setStartValue(self, value) -> None:
        self.start_value = value

    def setKeyValueAt(self, key, value) -> None:
        self.key_value = (key, value)

    def setEndValue(self, value) -> None:
        self.end_value = value

    def setDuration(self, duration: int) -> None:
        self.duration = duration

    def setLoopCount(self, count: int) -> None:
        self.loop_count = count

    def state(self):
        return "running" if self.started and not self.stopped else "stopped"

    def start(self) -> None:
        self.started = True
        self.stopped = False

    def stop(self) -> None:
        self.stopped = True


class _DummyStatusBar:
    def __init__(self) -> None:
        self.widgets: list[object] = []
        self.messages: list[tuple[str, int]] = []

    def addPermanentWidget(self, widget) -> None:
        self.widgets.append(widget)

    def removeWidget(self, widget) -> None:
        if widget in self.widgets:
            self.widgets.remove(widget)

    def showMessage(self, message: str, timeout: int) -> None:
        self.messages.append((message, timeout))


class _DummyMainWindow:
    def __init__(self) -> None:
        self._status_bar = _DummyStatusBar()

    def statusBar(self) -> _DummyStatusBar:
        return self._status_bar

    def findChild(self, widget_type, object_name: str):
        for widget in self._status_bar.widgets:
            if isinstance(widget, widget_type) and widget.object_name == object_name:
                return widget
        return None


def _fresh_aqs(monkeypatch: pytest.MonkeyPatch):
    core, config, _, _ = _fresh_auth_core(monkeypatch)
    main_window = _DummyMainWindow()
    messages: list[str] = []
    warnings: list[str] = []
    errors: list[str] = []

    freecad = types.ModuleType("FreeCAD")
    freecad.Console = types.SimpleNamespace(
        PrintMessage=lambda value: messages.append(value),
        PrintWarning=lambda value: warnings.append(value),
        PrintError=lambda value: errors.append(value),
    )
    freecad_gui = types.ModuleType("FreeCADGui")
    freecad_gui.getMainWindow = lambda: main_window
    qt_core = types.SimpleNamespace(
        QObject=object,
        Signal=_DummySignal,
        QTimer=_DummyTimer,
        QVariantAnimation=_DummyAnimation,
        QAbstractAnimation=types.SimpleNamespace(State=types.SimpleNamespace(Running="running")),
        Qt=types.SimpleNamespace(
            CursorShape=types.SimpleNamespace(PointingHandCursor="pointing"),
            ToolButtonStyle=types.SimpleNamespace(ToolButtonTextOnly="text_only"),
        ),
    )
    qt_widgets = types.SimpleNamespace(
        QToolButton=_DummyButton,
        QLabel=_DummyWidget,
        QPushButton=_DummyButton,
    )
    pyside = types.ModuleType("PySide6")
    pyside.QtCore = qt_core
    pyside.QtWidgets = qt_widgets
    telemetry = types.ModuleType("parashell_telemetry")
    telemetry.captured: list[tuple[str, object]] = []
    telemetry.capture_exception = lambda exc: telemetry.captured.append(("exception", exc))
    telemetry.capture_message = lambda message, level="info": telemetry.captured.append((level, message))
    monkeypatch.setitem(sys.modules, "FreeCAD", freecad)
    monkeypatch.setitem(sys.modules, "FreeCADGui", freecad_gui)
    monkeypatch.setitem(sys.modules, "PySide6", pyside)
    monkeypatch.setitem(sys.modules, "PySide6.QtCore", qt_core)
    monkeypatch.setitem(sys.modules, "PySide6.QtWidgets", qt_widgets)
    monkeypatch.setitem(sys.modules, "parashell_telemetry", telemetry)
    sys.modules["auth_core"] = core
    sys.modules["auth_config"] = config
    sys.modules.pop("aqs", None)
    _DummyTimer.single_shots = []
    aqs = importlib.import_module("aqs")
    return aqs, core, config, main_window, messages, warnings, errors, telemetry


def test_aqs_start_creates_status_button_and_signed_out_state(monkeypatch: pytest.MonkeyPatch) -> None:
    aqs, core, config, main_window, *_ = _fresh_aqs(monkeypatch)
    monkeypatch.setattr(core, "current_session", lambda: None)
    monkeypatch.setattr(core, "is_signed_in", lambda: False)
    slot = aqs.AuthStatusSlot()
    slot.start()
    assert slot._button.object_name == config.STATUS_OBJECT_NAME
    assert slot._button.text == "Sign in"
    assert slot._button.tooltip == "Sign in to your Parashell account"
    assert slot._button.enabled is True
    assert main_window.statusBar().widgets == [slot._button]


def test_aqs_refresh_shows_masked_signed_in_email(monkeypatch: pytest.MonkeyPatch) -> None:
    aqs, core, *_ = _fresh_aqs(monkeypatch)
    monkeypatch.setattr(core, "current_session", lambda: {"user": {"email": "person@example.com"}})
    monkeypatch.setattr(core, "is_signed_in", lambda: True)
    monkeypatch.setattr(aqs.AuthStatusSlot, "_spawn_mecontrol", lambda self: None)
    slot = aqs.AuthStatusSlot()
    slot._button = _DummyButton()
    slot._refresh()
    assert slot._button.text == "Signed in as p*****@e******.com"
    assert slot._button.tooltip == "View your Parashell account details"


def test_aqs_confirm_click_then_second_click_signs_out(monkeypatch: pytest.MonkeyPatch) -> None:
    aqs, core, *_ = _fresh_aqs(monkeypatch)
    signed_in = {"value": True}
    sign_out_calls: list[bool] = []
    monkeypatch.setattr(core, "current_session", lambda: {"user": {"email": "person@example.com"}} if signed_in["value"] else None)
    monkeypatch.setattr(core, "is_signed_in", lambda: signed_in["value"])

    def sign_out() -> None:
        sign_out_calls.append(True)
        signed_in["value"] = False

    monkeypatch.setattr(core, "sign_out", sign_out)
    slot = aqs.AuthStatusSlot()
    slot._button = _DummyButton()
    slot._on_click()
    assert slot._confirm_active is True
    assert slot._button.text == "Press again to sign out"
    slot._on_click()
    assert sign_out_calls == [True]
    assert slot._button.text == "Sign in"


def test_aqs_end_login_success_sets_callback_success_and_refreshes(monkeypatch: pytest.MonkeyPatch) -> None:
    aqs, core, config, _, messages, *_ = _fresh_aqs(monkeypatch)
    monkeypatch.setattr(core, "current_session", lambda: {"user": {"email": "person@example.com"}})
    monkeypatch.setattr(core, "is_signed_in", lambda: True)
    monkeypatch.setattr(aqs.AuthStatusSlot, "_ensure_polling", lambda self: None)
    flow = types.SimpleNamespace(states=[], set_state=lambda state: flow.states.append(state), close=lambda: None)
    slot = aqs.AuthStatusSlot()
    slot._button = _DummyButton()
    slot._flow = flow
    slot._end_login(session={"user": {"email": "person@example.com"}})
    assert flow.states == [config.STATUS_SUCCESS]
    assert _DummyTimer.single_shots[-1][0] == config.CALLBACK_GRACE_MS
    assert "signed in as person@example.com" in messages[-1]
    assert slot._button.text == "Signed in as p*****@e******.com"


def test_aqs_end_login_failure_sets_callback_failure_and_status_message(monkeypatch: pytest.MonkeyPatch) -> None:
    aqs, core, config, main_window, _, warnings, _, telemetry = _fresh_aqs(monkeypatch)
    monkeypatch.setattr(core, "current_session", lambda: None)
    monkeypatch.setattr(core, "is_signed_in", lambda: False)
    flow = types.SimpleNamespace(states=[], set_state=lambda state: flow.states.append(state), close=lambda: None)
    slot = aqs.AuthStatusSlot()
    slot._button = _DummyButton()
    slot._flow = flow
    slot._end_login(error="bad login")
    assert flow.states == [config.STATUS_FAILURE]
    assert "bad login" in warnings[-1]
    assert telemetry.captured[-1] == ("error", "Auth: sign-in failed: bad login")
    assert main_window.statusBar().messages[-1] == ("Parashell sign-in failed: bad login", 6000)
    assert slot._button.text == "Sign in"


def test_aqs_mecontrol_payload_toggles_setup_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    aqs, core, _, main_window, _, warnings, *_ = _fresh_aqs(monkeypatch)
    saved_payloads: list[dict] = []
    monkeypatch.setattr(core, "is_signed_in", lambda: True)
    monkeypatch.setattr(core, "current_session", lambda: {"user": {"email": "person@example.com"}})
    monkeypatch.setattr(core, "update_mecontrol", lambda payload: saved_payloads.append(payload))
    slot = aqs.AuthStatusSlot()
    slot._button = _DummyButton()
    slot._on_mecontrol({"isSetup": True, "account": {"name": "Needs Setup"}})
    assert saved_payloads == [{"isSetup": True, "account": {"name": "Needs Setup"}}]
    assert slot._setup_alerted is True
    assert "continue setting up" in warnings[-1]
    assert len(main_window.statusBar().widgets) == 2
    assert slot._pulse_anim.started is True
    slot._on_mecontrol({"isSetup": False})
    assert slot._setup_alerted is False
    assert main_window.statusBar().widgets == []
    assert slot._pulse_anim.stopped is True


def test_aqs_install_schedules_deferred_start(monkeypatch: pytest.MonkeyPatch) -> None:
    aqs, *_ = _fresh_aqs(monkeypatch)
    aqs.install()
    assert _DummyTimer.single_shots[-1] == (2000, aqs._start)
