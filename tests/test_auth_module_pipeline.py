from __future__ import annotations

import base64
import io
import json
import os
import stat
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from parashell_test_support import AUTH_DIR, REPO_ROOT


@pytest.fixture()
def auth_modules(monkeypatch: pytest.MonkeyPatch):
    while str(AUTH_DIR) in sys.path:
        sys.path.remove(str(AUTH_DIR))
    sys.path.insert(0, str(AUTH_DIR))
    for name in ("auth_core", "auth_config", "hostcontrol"):
        sys.modules.pop(name, None)
    import auth_config
    import auth_core
    import hostcontrol

    services = {
        "wos": {
            "host": "authkit.test/",
            "extra_data": {
                "client_id": "client_test_123",
                "api_base": "https://api.authkit.test/",
                "authorize_path": "/oauth/authorize",
                "authenticate_path": "/oauth/token",
                "loopback_host": "127.0.0.1",
                "callback_path": "/callback",
            },
        },
        "app": {
            "host": "app.parashell.test/",
            "extra_data": {
                "mecontrol_path": "/api/mecontrol",
                "setup_path": "/setup",
            },
        },
    }

    def fetch_service(service_id: str) -> dict[str, Any]:
        return dict(services[service_id])

    monkeypatch.setattr(auth_config, "_fetch_service", fetch_service)
    auth_config._service_cache.clear()
    auth_config._resolved_domain = None
    auth_config._resolved_app_domain = None
    auth_config._resolved_client_id = None
    return auth_core, auth_config, hostcontrol, services


SMOKE_ENDPOINT_CASES = [
    ("authkit_domain", "authkit.test"),
    ("client_id", "client_test_123"),
    ("app_domain", "app.parashell.test"),
    ("app_base_url", "https://app.parashell.test"),
    ("mecontrol_url", "https://app.parashell.test/api/mecontrol"),
    ("app_setup_url", "https://app.parashell.test/setup"),
    ("api_base", "https://api.authkit.test"),
    ("authorize_url", "https://api.authkit.test/oauth/authorize"),
    ("authenticate_url", "https://api.authkit.test/oauth/token"),
    ("loopback_host", "127.0.0.1"),
    ("callback_path", "/callback"),
    ("user_agent", "PS-Auth/0.1.0"),
]


@pytest.mark.auth
@pytest.mark.smoke
@pytest.mark.parametrize("function_name, expected", SMOKE_ENDPOINT_CASES)
def test_auth_config_smoke_resolves_endpoint_contracts(auth_modules, function_name, expected):
    _auth_core, auth_config, _hostcontrol, _services = auth_modules
    assert getattr(auth_config, function_name)() == expected


LOOPBACK_CASES = [
    ("localhost", True),
    ("LOCALHOST:3000", True),
    ("127.0.0.1", True),
    ("127.99.1.2:8080", True),
    ("[::1]:8000", True),
    ("0.0.0.0", False),
    ("parashell.cloud", False),
    ("10.0.0.1", False),
]


@pytest.mark.auth
@pytest.mark.unit
@pytest.mark.parametrize("host, expected", LOOPBACK_CASES)
def test_auth_config_loopback_detection(auth_modules, host, expected):
    _auth_core, auth_config, _hostcontrol, _services = auth_modules
    assert auth_config._is_loopback_host(host) is expected


MASK_EMAIL_CASES = []
for local in ["a", "ab", "odin", "long.name", "x_y-z", "unicode"]:
    for domain in ["e.com", "example.com", "sub.domain", "localhost"]:
        email = f"{local}@{domain}"
        expected_local = local if len(local) == 1 else local[0] + "*" * (len(local) - 1)
        if "." in domain:
            name, _, tld = domain.rpartition(".")
            expected_domain = (name if len(name) == 1 else name[0] + "*" * (len(name) - 1)) + "." + tld
        else:
            expected_domain = domain if len(domain) == 1 else domain[0] + "*" * (len(domain) - 1)
        MASK_EMAIL_CASES.append((email, f"{expected_local}@{expected_domain}"))
MASK_EMAIL_CASES.extend([("", ""), ("invalid", "i******"), ("z", "z")])


@pytest.mark.auth
@pytest.mark.privacy
@pytest.mark.parametrize("email, expected", MASK_EMAIL_CASES)
def test_auth_config_masks_email_without_revealing_middle(auth_modules, email, expected):
    _auth_core, auth_config, _hostcontrol, _services = auth_modules
    assert auth_config.mask_email(email) == expected


JWT_CLAIM_CASES = []
for index in range(120):
    claims = {
        "sub": f"user_{index}",
        "email": f"person{index}@example.com",
        "exp": 2_000_000_000 + index,
        "roles": ["user", f"role_{index % 5}"],
    }
    payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    JWT_CLAIM_CASES.append((f"header.{payload}.signature", claims))


@pytest.mark.auth
@pytest.mark.unit
@pytest.mark.parametrize("token, claims", JWT_CLAIM_CASES)
def test_auth_core_decodes_valid_jwt_claim_shapes(auth_modules, token, claims):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    assert auth_core.decode_jwt_claims(token) == claims


BAD_JWT_CASES = ["", "onepart", "a.b", "a.%%%%.c", "a.W10.c", "a.bnVsbA.c", "a.MTIz.c"]


@pytest.mark.auth
@pytest.mark.security
@pytest.mark.parametrize("token", BAD_JWT_CASES)
def test_auth_core_rejects_bad_jwt_payloads_as_empty_claims(auth_modules, token):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    assert auth_core.decode_jwt_claims(token) == {}


SESSION_RESPONSE_CASES = []
for index in range(90):
    SESSION_RESPONSE_CASES.append(
        {
            "access_token": f"access_{index}",
            "refresh_token": f"refresh_{index}",
            "expires_in": 300 + index,
            "token_type": "Bearer",
            "organization_id": f"org_{index % 3}",
            "user": {
                "id": f"user_{index}",
                "email": f"user{index}@example.com",
                "email_verified": index % 2 == 0,
                "first_name": "Test",
                "last_name": f"User{index}",
                "profile_picture_url": "https://example.com/p.png",
            },
        }
    )


@pytest.mark.auth
@pytest.mark.unit
@pytest.mark.parametrize("response", SESSION_RESPONSE_CASES)
def test_auth_core_build_session_maps_workos_user_contract(auth_modules, response):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    before = int(time.time())
    session = auth_core.build_session(response)
    assert session["version"] == 1
    assert session["authkit_domain"] == "authkit.test"
    assert session["client_id"] == "client_test_123"
    assert session["access_token"] == response["access_token"]
    assert session["refresh_token"] == response["refresh_token"]
    assert session["token_type"] == "Bearer"
    assert session["access_token_expires_at"] >= before + response["expires_in"]
    assert session["user"]["sub"] == response["user"]["id"]
    assert session["user"]["name"] == f"Test User{response['user']['id'].split('_')[1]}"
    assert session["user"]["org_id"] == response["organization_id"]


@pytest.mark.auth
@pytest.mark.unit
def test_auth_core_pkce_and_state_are_url_safe_and_unique(auth_modules):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    values = set()
    alphabet = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")
    for _ in range(40):
        verifier, challenge = auth_core.generate_pkce()
        state = auth_core.generate_state()
        assert 43 <= len(verifier) <= 128
        assert len(challenge) == 43
        assert len(state) == 32
        assert set(verifier) <= alphabet
        assert set(challenge) <= alphabet
        assert set(state) <= alphabet
        values.update({verifier, challenge, state})
    assert len(values) == 120


@pytest.mark.auth
@pytest.mark.integration
def test_auth_core_token_store_save_load_clear_round_trip(auth_modules, tmp_path: Path):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    path = tmp_path / "nested" / "auth.json"
    store = auth_core.TokenStore(str(path))
    session = {"refresh_token": "refresh", "access_token": "access", "user": {"email": "a@b.com"}}
    store.save(session)
    assert store.load() == session
    if os.name != "nt":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    store.clear()
    assert store.load() is None


@pytest.mark.auth
@pytest.mark.integration
def test_auth_core_callback_server_success_status_and_favicon_fallback(auth_modules, monkeypatch):
    auth_core, auth_config, _hostcontrol, _services = auth_modules
    monkeypatch.setattr(auth_core, "_icon_bytes", lambda state: (b"ico-" + state.encode()))
    flow = auth_core.LoginFlow()
    try:
        parsed = urllib.parse.urlsplit(flow.redirect_uri)
        callback = f"{flow.redirect_uri}?code=abc&state={flow._state}"
        with urllib.request.urlopen(callback, timeout=3) as response:
            body = response.read().decode("utf-8")
        assert "Authentication Successful" in body
        assert flow.poll_for_code() == "abc"
        flow.set_state(auth_config.STATUS_SUCCESS)
        with urllib.request.urlopen(f"http://{parsed.netloc}/status", timeout=3) as response:
            assert json.loads(response.read().decode()) == {"state": "success"}
        with urllib.request.urlopen(f"http://{parsed.netloc}/favicon.ico?s=unknown", timeout=3) as response:
            assert response.read() == b"ico-unknown"
    finally:
        flow.close()


@pytest.mark.auth
@pytest.mark.integration
def test_auth_core_callback_server_failure_sets_terminal_state(auth_modules):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    flow = auth_core.LoginFlow()
    try:
        with urllib.request.urlopen(f"{flow.redirect_uri}?error=access_denied&error_description=No", timeout=3) as response:
            body = response.read().decode("utf-8")
        assert "Authentication Failed" in body
        with pytest.raises(auth_core.AuthError, match="No"):
            flow.poll_for_code()
    finally:
        flow.close()


@pytest.mark.auth
@pytest.mark.network
def test_auth_core_authenticate_posts_json_and_reads_success(auth_modules, monkeypatch):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    captured = {}

    class FakeResponse:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return json.dumps({"access_token": "access", "refresh_token": "refresh"}).encode()

    def fake_urlopen(request, timeout, context):
        captured["url"] = request.full_url
        captured["method"] = request.get_method()
        captured["body"] = json.loads(request.data.decode())
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(auth_core.urllib.request, "urlopen", fake_urlopen)
    response = auth_core._authenticate({"grant_type": "refresh_token", "refresh_token": "r"})
    assert response["access_token"] == "access"
    assert captured == {
        "url": "https://api.authkit.test/oauth/token",
        "method": "POST",
        "body": {"grant_type": "refresh_token", "refresh_token": "r"},
        "timeout": 30.0,
    }


@pytest.mark.auth
@pytest.mark.network
def test_auth_core_authenticate_converts_http_and_url_errors(auth_modules, monkeypatch):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    error = urllib.error.HTTPError("url", 400, "bad", {}, io.BytesIO(b'{"error_description":"denied"}'))
    monkeypatch.setattr(auth_core.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(error))
    with pytest.raises(auth_core.AuthError, match="denied"):
        auth_core._authenticate({})

    monkeypatch.setattr(auth_core.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(urllib.error.URLError("offline")))
    with pytest.raises(auth_core.AuthError, match="offline"):
        auth_core._authenticate({})


@pytest.mark.auth
@pytest.mark.integration
def test_auth_core_valid_access_token_refreshes_expired_session_once(auth_modules, tmp_path: Path, monkeypatch):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    store = auth_core.TokenStore(str(tmp_path / "auth.json"))
    monkeypatch.setattr(auth_core, "_store", store)
    store.save({"refresh_token": "refresh", "access_token": "old", "access_token_expires_at": 1, "user": {"email": "old@example.com"}})
    monkeypatch.setattr(auth_core, "refresh_session", lambda session: {"refresh_token": "new-refresh", "access_token": "new", "access_token_expires_at": int(time.time()) + 600, "user": session["user"]})
    assert auth_core.valid_access_token() == "new"
    assert store.load()["refresh_token"] == "new-refresh"


@pytest.mark.auth
@pytest.mark.integration
def test_auth_core_update_mecontrol_persists_account_name(auth_modules, tmp_path: Path, monkeypatch):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    store = auth_core.TokenStore(str(tmp_path / "auth.json"))
    monkeypatch.setattr(auth_core, "_store", store)
    store.save({"refresh_token": "refresh", "access_token": "access", "user": {"name": "Old"}})
    updated = auth_core.update_mecontrol({"account": {"name": "New Name"}})
    assert updated["user"]["name"] == "New Name"
    assert store.load()["mecontrol"]["account"]["name"] == "New Name"


HOSTCONTROL_DOCUMENT_CASES = []
for index in range(90):
    HOSTCONTROL_DOCUMENT_CASES.append(
        {
            "schema": 1,
            "services": {
                f"svc_{index}": {
                    "host": f"service{index}.example.com",
                    "extra_data": {"path": f"/v{index}"},
                }
            },
        }
    )


@pytest.mark.auth
@pytest.mark.unit
@pytest.mark.parametrize("document", HOSTCONTROL_DOCUMENT_CASES)
def test_hostcontrol_fetch_service_returns_requested_service(auth_modules, document, monkeypatch):
    _auth_core, _auth_config, hostcontrol, _services = auth_modules
    monkeypatch.setattr(hostcontrol, "fetch_document", lambda user_agent: document)
    service_id = next(iter(document["services"]))
    assert hostcontrol.fetch_service(service_id, "agent") == document["services"][service_id]


@pytest.mark.auth
@pytest.mark.unit
def test_auth_config_service_cache_uses_cached_values_until_forced(auth_modules):
    _auth_core, auth_config, _hostcontrol, services = auth_modules
    assert auth_config.client_id() == "client_test_123"
    services["wos"]["extra_data"]["client_id"] = "client_rotated"
    assert auth_config.client_id() == "client_test_123"
    assert auth_config.client_id(force=True) == "client_rotated"
    assert auth_config.client_id() == "client_rotated"


@pytest.mark.auth
@pytest.mark.unit
@pytest.mark.parametrize(
    "service_id, mutation, function_name, message",
    [
        ("wos", lambda service: service.pop("host"), "authkit_domain", "has no host"),
        ("app", lambda service: service.update({"host": ""}), "app_domain", "has no host"),
        ("wos", lambda service: service.pop("extra_data"), "client_id", "has no extra_data"),
        (
            "wos",
            lambda service: service["extra_data"].pop("client_id"),
            "client_id",
            "has no client_id",
        ),
        (
            "app",
            lambda service: service["extra_data"].update({"setup_path": ""}),
            "app_setup_url",
            "has no setup_path",
        ),
    ],
)
def test_auth_config_rejects_malformed_hostcontrol_service_contracts(
    auth_modules, service_id, mutation, function_name, message
):
    _auth_core, auth_config, _hostcontrol, services = auth_modules
    mutation(services[service_id])
    with pytest.raises(ValueError, match=message):
        getattr(auth_config, function_name)(force=True) if function_name.endswith("domain") else getattr(auth_config, function_name)()


@pytest.mark.auth
@pytest.mark.unit
@pytest.mark.parametrize(
    "domain, expected",
    [
        ("localhost:3000", "http://localhost:3000"),
        ("127.0.0.1:8080", "http://127.0.0.1:8080"),
        ("[::1]:9000", "http://[::1]:9000"),
        ("app.example.com", "https://app.example.com"),
        ("https://already.example.com/", "https://already.example.com"),
        ("http://insecure.local/", "http://insecure.local"),
    ],
)
def test_auth_config_app_base_url_chooses_expected_scheme(auth_modules, domain, expected):
    _auth_core, auth_config, _hostcontrol, services = auth_modules
    services["app"]["host"] = domain
    assert auth_config.app_base_url() == expected


@pytest.mark.auth
@pytest.mark.integration
def test_login_flow_authorize_url_contains_oauth_pkce_contract(auth_modules):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    flow = auth_core.LoginFlow()
    try:
        parsed = urllib.parse.urlsplit(flow.authorize_url())
        query = urllib.parse.parse_qs(parsed.query)
        assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == "https://api.authkit.test/oauth/authorize"
        assert query["client_id"] == ["client_test_123"]
        assert query["redirect_uri"] == [flow.redirect_uri]
        assert query["response_type"] == ["code"]
        assert query["provider"] == ["authkit"]
        assert query["state"] == [flow._state]
        assert query["code_challenge"] == [flow._challenge]
        assert query["code_challenge_method"] == ["S256"]
    finally:
        flow.close()


@pytest.mark.auth
@pytest.mark.integration
def test_login_flow_wait_for_code_times_out_without_callback(auth_modules):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    flow = auth_core.LoginFlow()
    try:
        started = time.monotonic()
        with pytest.raises(auth_core.AuthError, match="Timed out"):
            flow.wait_for_code(timeout=0.01)
        assert time.monotonic() - started < 0.5
    finally:
        flow.close()


@pytest.mark.auth
@pytest.mark.unit
@pytest.mark.parametrize(
    "result, message",
    [
        ({"error": "access_denied", "error_description": "Denied by user"}, "Denied by user"),
        ({"error": "server_error"}, "server_error"),
        ({"code": "abc", "state": "wrong"}, "State mismatch"),
        ({"state": "expected"}, "No authorization code"),
    ],
)
def test_login_flow_validate_rejects_bad_callback_results(auth_modules, result, message):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    flow = auth_core.LoginFlow()
    try:
        flow._state = "expected"
        with pytest.raises(auth_core.AuthError, match=message):
            flow._validate(result)
    finally:
        flow.close()


@pytest.mark.auth
@pytest.mark.integration
def test_login_flow_exchange_uses_authorization_code_verifier_and_builds_session(auth_modules, monkeypatch):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    flow = auth_core.LoginFlow()
    captured = {}
    try:
        def fake_authenticate(fields):
            captured.update(fields)
            return {
                "access_token": "access",
                "refresh_token": "refresh",
                "expires_in": 120,
                "user": {"id": "user_1", "email": "u@example.com"},
            }

        monkeypatch.setattr(auth_core, "_authenticate", fake_authenticate)
        session = flow.exchange("code_123")
        assert captured == {
            "grant_type": "authorization_code",
            "client_id": "client_test_123",
            "code": "code_123",
            "code_verifier": flow._verifier,
        }
        assert session["access_token"] == "access"
        assert session["user"]["sub"] == "user_1"
    finally:
        flow.close()


@pytest.mark.auth
@pytest.mark.unit
def test_auth_core_build_session_falls_back_to_jwt_sub_and_exp(auth_modules, monkeypatch):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    monkeypatch.setattr(auth_core.time, "time", lambda: 1_000)
    payload = base64.urlsafe_b64encode(json.dumps({"sub": "jwt_sub", "exp": 2_000}).encode()).decode().rstrip("=")
    session = auth_core.build_session({"access_token": f"h.{payload}.s", "user": {}})
    assert session["user"]["sub"] == "jwt_sub"
    assert session["access_token_expires_at"] == 2_000
    assert session["obtained_at"] == 1_000


@pytest.mark.auth
@pytest.mark.unit
def test_auth_core_build_session_uses_fallback_ttl_when_no_expiry(auth_modules, monkeypatch):
    auth_core, auth_config, _hostcontrol, _services = auth_modules
    monkeypatch.setattr(auth_core.time, "time", lambda: 1_000)
    session = auth_core.build_session({"access_token": "opaque", "user": {"id": "user"}})
    assert session["access_token_expires_at"] == 1_000 + auth_config.ACCESS_TOKEN_FALLBACK_TTL


@pytest.mark.auth
@pytest.mark.unit
def test_refresh_session_preserves_refresh_token_and_existing_user_when_response_omits_them(auth_modules, monkeypatch):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    session = {"refresh_token": "old_refresh", "user": {"email": "saved@example.com", "name": "Saved"}}
    captured = {}

    def fake_authenticate(fields):
        captured.update(fields)
        return {"access_token": "new_access", "expires_in": 60, "user": {}}

    monkeypatch.setattr(auth_core, "_authenticate", fake_authenticate)
    refreshed = auth_core.refresh_session(session)
    assert captured == {
        "grant_type": "refresh_token",
        "client_id": "client_test_123",
        "refresh_token": "old_refresh",
    }
    assert refreshed["refresh_token"] == "old_refresh"
    assert refreshed["user"] == session["user"]


@pytest.mark.auth
@pytest.mark.unit
def test_refresh_session_requires_refresh_token(auth_modules):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    with pytest.raises(auth_core.AuthError, match="No refresh token"):
        auth_core.refresh_session({})


@pytest.mark.auth
@pytest.mark.integration
def test_auth_core_valid_access_token_reuses_unexpired_token_without_refresh(auth_modules, tmp_path: Path, monkeypatch):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    store = auth_core.TokenStore(str(tmp_path / "auth.json"))
    monkeypatch.setattr(auth_core, "_store", store)
    store.save({"refresh_token": "refresh", "access_token": "still-valid", "access_token_expires_at": int(time.time()) + 600})
    monkeypatch.setattr(auth_core, "refresh_session", lambda session: pytest.fail("refresh should not run"))
    assert auth_core.valid_access_token() == "still-valid"


@pytest.mark.auth
@pytest.mark.integration
def test_auth_core_valid_access_token_respects_leeway_and_refreshes_near_expiry(auth_modules, tmp_path: Path, monkeypatch):
    auth_core, auth_config, _hostcontrol, _services = auth_modules
    store = auth_core.TokenStore(str(tmp_path / "auth.json"))
    monkeypatch.setattr(auth_core, "_store", store)
    store.save({
        "refresh_token": "refresh",
        "access_token": "nearly-expired",
        "access_token_expires_at": int(time.time()) + auth_config.ACCESS_TOKEN_LEEWAY - 1,
    })
    monkeypatch.setattr(auth_core, "refresh_session", lambda session: {"refresh_token": "refresh", "access_token": "renewed", "access_token_expires_at": int(time.time()) + 600})
    assert auth_core.valid_access_token() == "renewed"


@pytest.mark.auth
@pytest.mark.integration
def test_auth_core_store_facade_current_user_sign_in_and_sign_out(auth_modules, tmp_path: Path, monkeypatch):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    store = auth_core.TokenStore(str(tmp_path / "auth.json"))
    monkeypatch.setattr(auth_core, "_store", store)
    assert auth_core.current_session() is None
    assert auth_core.current_user() is None
    assert auth_core.is_signed_in() is False
    store.save({"refresh_token": "refresh", "user": {"email": "person@example.com"}})
    assert auth_core.current_user() == {"email": "person@example.com"}
    assert auth_core.is_signed_in() is True
    auth_core.sign_out()
    assert auth_core.is_signed_in() is False


@pytest.mark.auth
@pytest.mark.integration
def test_token_store_ignores_missing_invalid_or_incomplete_files(auth_modules, tmp_path: Path):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    path = tmp_path / "auth.json"
    store = auth_core.TokenStore(str(path))
    assert store.load() is None
    path.write_text("not json", encoding="utf-8")
    assert store.load() is None
    path.write_text(json.dumps({"access_token": "access"}), encoding="utf-8")
    assert store.load() is None


@pytest.mark.auth
@pytest.mark.network
def test_fetch_mecontrol_sends_bearer_token_and_returns_json_object(auth_modules, monkeypatch):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    captured = {}

    class FakeResponse:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return json.dumps({"account": {"name": "Parashell"}}).encode()

    def fake_urlopen(request, timeout, context):
        captured["url"] = request.full_url
        captured["authorization"] = request.headers["Authorization"]
        captured["accept"] = request.headers["Accept"]
        captured["method"] = request.get_method()
        return FakeResponse()

    monkeypatch.setattr(auth_core.urllib.request, "urlopen", fake_urlopen)
    assert auth_core.fetch_mecontrol("token") == {"account": {"name": "Parashell"}}
    assert captured == {
        "url": "https://app.parashell.test/api/mecontrol",
        "authorization": "Bearer token",
        "accept": "application/json",
        "method": "GET",
    }


@pytest.mark.auth
@pytest.mark.network
def test_fetch_mecontrol_returns_empty_dict_for_non_object_payload(auth_modules, monkeypatch):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules

    class FakeResponse:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return json.dumps(["not", "an", "object"]).encode()

    monkeypatch.setattr(auth_core.urllib.request, "urlopen", lambda *args, **kwargs: FakeResponse())
    assert auth_core.fetch_mecontrol("token") == {}


@pytest.mark.auth
@pytest.mark.integration
@pytest.mark.parametrize("payload", [None, [], "bad"])
def test_update_mecontrol_rejects_non_dict_payloads(auth_modules, tmp_path: Path, monkeypatch, payload):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    store = auth_core.TokenStore(str(tmp_path / "auth.json"))
    monkeypatch.setattr(auth_core, "_store", store)
    store.save({"refresh_token": "refresh", "user": {"name": "Old"}})
    assert auth_core.update_mecontrol(payload) is None
    assert "mecontrol" not in store.load()


@pytest.mark.auth
@pytest.mark.integration
def test_update_mecontrol_returns_none_without_session(auth_modules, tmp_path: Path, monkeypatch):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    monkeypatch.setattr(auth_core, "_store", auth_core.TokenStore(str(tmp_path / "auth.json")))
    assert auth_core.update_mecontrol({"account": {"name": "New"}}) is None


@pytest.mark.auth
@pytest.mark.unit
@pytest.mark.parametrize(
    "body, expected",
    [
        (b'{"error_description":"Detailed"}', "Detailed"),
        (b'{"error":"short_error"}', "short_error"),
        (b'{"message":"fallback message"}', "fallback message"),
        (b'["list"]', '["list"]'),
        (b'not-json', "HTTP 418"),
    ],
)
def test_read_error_extracts_best_available_http_error_message(auth_modules, body, expected):
    auth_core, _auth_config, _hostcontrol, _services = auth_modules
    error = urllib.error.HTTPError("url", 418, "teapot", {}, io.BytesIO(body))
    assert auth_core._read_error(error) == expected


@pytest.mark.auth
@pytest.mark.unit
def test_hostcontrol_fetch_service_rejects_missing_services_and_missing_service(auth_modules, monkeypatch):
    _auth_core, _auth_config, hostcontrol, _services = auth_modules
    monkeypatch.setattr(hostcontrol, "fetch_document", lambda user_agent: {"schema": 1})
    with pytest.raises(hostcontrol.HostControlError, match="missing services"):
        hostcontrol.fetch_service("wos", "agent")
    monkeypatch.setattr(hostcontrol, "fetch_document", lambda user_agent: {"schema": 1, "services": {}})
    with pytest.raises(hostcontrol.HostControlError, match="no service wos"):
        hostcontrol.fetch_service("wos", "agent")



@pytest.mark.auth
@pytest.mark.smoke
def test_auth_ci_workflow_runs_on_main_push_and_auth_pr_path_changes():
    workflow = (REPO_ROOT / ".github" / "workflows" / "auth-module-tests.yml").read_text(encoding="utf-8")
    assert "name: Auth Module Tests" in workflow
    assert "pull_request:" in workflow
    assert "push:" in workflow
    assert 'branches:\n      - main' in workflow
    assert '"modules/src/auth/**"' in workflow
    assert '"tests/test_auth_module_pipeline.py"' in workflow
    assert '"pytest.ini"' in workflow


@pytest.mark.auth
@pytest.mark.smoke
@pytest.mark.parametrize("python_version", ["3.10", "3.11", "3.12", "3.13"])
def test_auth_ci_workflow_keeps_supported_python_matrix(python_version):
    workflow = (REPO_ROOT / ".github" / "workflows" / "auth-module-tests.yml").read_text(encoding="utf-8")
    assert f'"{python_version}"' in workflow


@pytest.mark.auth
@pytest.mark.smoke
@pytest.mark.parametrize(
    "required_command",
    [
        "python -m compileall -q modules/src/auth tests/test_auth_module_pipeline.py tests/conftest.py tests/parashell_test_support.py",
        'python -m pytest tests/test_auth_module_pipeline.py -q -m "auth and smoke" --strict-markers --strict-config',
        "python -m pytest tests/test_auth_module_pipeline.py -q -m auth --strict-markers --strict-config",
        "ruff check --select E9,F63,F7 modules/src/auth tests/test_auth_module_pipeline.py tests/conftest.py tests/parashell_test_support.py",
        "bandit -q -r modules/src/auth -lll -iii",
    ],
)
def test_auth_ci_workflow_keeps_required_auth_pipeline_commands(required_command):
    workflow = (REPO_ROOT / ".github" / "workflows" / "auth-module-tests.yml").read_text(encoding="utf-8")
    assert required_command in workflow


@pytest.mark.auth
@pytest.mark.network
def test_hostcontrol_fetch_document_sends_device_header_and_validates_schema(auth_modules, monkeypatch):
    _auth_core, _auth_config, hostcontrol, _services = auth_modules
    captured = {}

    class FakeResponse:
        status = 200
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return json.dumps({"schema": hostcontrol.HOSTCONTROL_SCHEMA, "services": {}}).encode()

    def fake_urlopen(request, timeout, context):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["method"] = request.get_method()
        captured["user_agent"] = request.headers["User-agent"]
        captured["accept"] = request.headers["Accept"]
        captured["device"] = request.headers.get(hostcontrol.DEVICE_ID_HEADER) or request.headers.get("X-parashell-d-id")
        return FakeResponse()

    monkeypatch.setattr(hostcontrol, "device_id", lambda: "device-123")
    monkeypatch.setattr(hostcontrol.urllib.request, "urlopen", fake_urlopen)
    assert hostcontrol.fetch_document("agent/1") == {"schema": 1, "services": {}}
    assert captured == {
        "url": hostcontrol.HOSTCONTROL_URL,
        "timeout": hostcontrol.HOSTCONTROL_TIMEOUT,
        "method": "GET",
        "user_agent": "agent/1",
        "accept": "application/json",
        "device": "device-123",
    }


@pytest.mark.auth
@pytest.mark.security
@pytest.mark.parametrize(
    "body, message",
    [
        (b"not json", "invalid JSON"),
        (json.dumps({"schema": 999, "services": {}}).encode(), "unexpected HostControl schema"),
        (json.dumps(["not", "object"]).encode(), "unexpected HostControl schema"),
    ],
)
def test_hostcontrol_fetch_document_kills_on_malformed_document(auth_modules, monkeypatch, body, message):
    _auth_core, _auth_config, hostcontrol, _services = auth_modules
    hostcontrol._killed = False

    class FakeResponse:
        status = 200
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return body

    monkeypatch.setattr(hostcontrol.urllib.request, "urlopen", lambda *args, **kwargs: FakeResponse())
    with pytest.raises(hostcontrol.HostControlError, match=message):
        hostcontrol.fetch_document("agent/1")
    assert hostcontrol.is_killed() is True


@pytest.mark.auth
@pytest.mark.security
@pytest.mark.parametrize(
    "exception, message",
    [
        (urllib.error.HTTPError("url", 403, "forbidden", {}, io.BytesIO(b"")), "status 403"),
        (urllib.error.URLError("offline"), "unreachable: offline"),
    ],
)
def test_hostcontrol_fetch_document_kills_on_http_or_url_errors(auth_modules, monkeypatch, exception, message):
    _auth_core, _auth_config, hostcontrol, _services = auth_modules
    hostcontrol._killed = False
    monkeypatch.setattr(hostcontrol.urllib.request, "urlopen", lambda *args, **kwargs: (_ for _ in ()).throw(exception))
    with pytest.raises(hostcontrol.HostControlError, match=message):
        hostcontrol.fetch_document("agent/1")
    assert hostcontrol.is_killed() is True


@pytest.mark.auth
@pytest.mark.security
def test_hostcontrol_register_kill_invokes_callbacks_once_and_immediately_after_kill(auth_modules):
    _auth_core, _auth_config, hostcontrol, _services = auth_modules
    hostcontrol._killed = False
    hostcontrol._kill_callbacks.clear()
    calls = []
    hostcontrol.register_kill(lambda: calls.append("first"))
    hostcontrol.register_kill(lambda: calls.append("second"))
    hostcontrol._kill()
    assert calls == ["first", "second"]
    assert hostcontrol._kill_callbacks == []
    hostcontrol.register_kill(lambda: calls.append("late"))
    assert calls == ["first", "second", "late"]
