from __future__ import annotations

import json
from urllib.error import URLError

import pytest


def test_env_strips_values(custom_auth, monkeypatch):
    monkeypatch.setenv("EXAMPLE", " value ")
    assert custom_auth._env("EXAMPLE") == "value"


def test_env_uses_default_for_missing(custom_auth, monkeypatch):
    monkeypatch.delenv("MISSING", raising=False)
    assert custom_auth._env("MISSING", " fallback ") == "fallback"


def test_token_fingerprint_is_sha256(custom_auth):
    assert custom_auth._token_fingerprint("secret") == "2bb80d537b1da3e38bd30361aa855686bde0eacd7162fef6a25fe97bf527a25b"


def test_claim_str_returns_first_present(custom_auth):
    assert custom_auth._claim_str({"b": "two"}, "a", "b") == "two"


@pytest.mark.parametrize("claims", [{}, {"a": ""}, {"a": 123}, {"a": None}])
def test_claim_str_returns_none_for_missing_or_invalid(custom_auth, claims):
    assert custom_auth._claim_str(claims, "a") is None


@pytest.mark.parametrize(
    "payload",
    [
        {"schema": 1, "services": {}},
        {"schema": 1, "services": {"wos": {"extra_data": {"client_id": "abc"}}}},
    ],
)
def test_hostcontrol_document_loads_valid_payload(custom_auth, monkeypatch, payload):
    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return json.dumps(payload).encode()
    monkeypatch.setattr(custom_auth, "urlopen", lambda request, timeout: Response())
    assert custom_auth._hostcontrol_document() == payload


@pytest.mark.parametrize("payload", [[], {}, {"schema": 2}, {"schema": "1"}])
def test_hostcontrol_document_rejects_bad_schema(custom_auth, monkeypatch, payload):
    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return json.dumps(payload).encode()
    monkeypatch.setattr(custom_auth, "urlopen", lambda request, timeout: Response())
    with pytest.raises(RuntimeError, match="unexpected schema"):
        custom_auth._hostcontrol_document()


@pytest.mark.parametrize("exc", [URLError("nope"), OSError("disk"), ValueError("json")])
def test_hostcontrol_document_wraps_fetch_errors(custom_auth, monkeypatch, exc):
    def boom(*args, **kwargs):
        raise exc
    monkeypatch.setattr(custom_auth, "urlopen", boom)
    with pytest.raises(RuntimeError, match="HostControl is unavailable"):
        custom_auth._hostcontrol_document()


@pytest.mark.parametrize(
    "document,error",
    [
        ({"schema": 1}, "missing services"),
        ({"schema": 1, "services": []}, "missing services"),
        ({"schema": 1, "services": {}}, "no service wos"),
        ({"schema": 1, "services": {"wos": []}}, "no service wos"),
        ({"schema": 1, "services": {"wos": {}}}, "has no extra_data"),
        ({"schema": 1, "services": {"wos": {"extra_data": []}}}, "has no extra_data"),
        ({"schema": 1, "services": {"wos": {"extra_data": {}}}}, "has no client_id"),
        ({"schema": 1, "services": {"wos": {"extra_data": {"client_id": " "}}}}, "has no client_id"),
    ],
)
def test_hostcontrol_extra_validates_shape(custom_auth, monkeypatch, document, error):
    monkeypatch.setattr(custom_auth, "_hostcontrol_document", lambda: document)
    with pytest.raises(RuntimeError, match=error):
        custom_auth._hostcontrol_extra("wos", "client_id")


def test_hostcontrol_extra_returns_stripped_value(custom_auth, monkeypatch):
    monkeypatch.setattr(custom_auth, "_hostcontrol_document", lambda: {"services": {"wos": {"extra_data": {"client_id": " abc "}}}})
    assert custom_auth._hostcontrol_extra("wos", "client_id") == "abc"


@pytest.mark.parametrize("audience", ["", "api://default"])
def test_decode_workos_access_token_passes_expected_decode_options(custom_auth, monkeypatch, audience):
    key = type("Key", (), {"key": "public"})()
    monkeypatch.setattr(custom_auth, "_workos_client_id", lambda: "client_123")
    monkeypatch.setenv("WORKOS_JWT_AUDIENCE", audience)
    monkeypatch.setattr(custom_auth, "_jwks_client", lambda: type("Client", (), {"get_signing_key_from_jwt": lambda self, token: key})())
    seen = {}
    def fake_decode(token, signing_key, **kwargs):
        seen.update(kwargs)
        return {"sub": "user", "client_id": "client_123"}
    monkeypatch.setattr(custom_auth.jwt, "decode", fake_decode)
    assert custom_auth._decode_workos_access_token("token")["sub"] == "user"
    assert seen["audience"] == (audience or None)
    assert seen["options"]["verify_aud"] is bool(audience)


@pytest.mark.parametrize(
    "claims,message",
    [
        ({"sub": "user", "client_id": "other"}, "different client"),
        ({"client_id": "client_123"}, "missing a subject"),
        ({"sub": "", "client_id": "client_123"}, "missing a subject"),
        ({"sub": 42, "client_id": "client_123"}, "missing a subject"),
    ],
)
def test_decode_workos_access_token_rejects_bad_claims(custom_auth, monkeypatch, claims, message):
    monkeypatch.setattr(custom_auth, "_workos_client_id", lambda: "client_123")
    monkeypatch.setattr(custom_auth, "_jwks_client", lambda: type("Client", (), {"get_signing_key_from_jwt": lambda self, token: type("Key", (), {"key": "public"})()})())
    monkeypatch.setattr(custom_auth.jwt, "decode", lambda *args, **kwargs: claims)
    with pytest.raises(custom_auth.ProxyException, match=message):
        custom_auth._decode_workos_access_token("token")


def test_user_api_key_auth_maps_claims(custom_auth, monkeypatch):
    monkeypatch.setattr(custom_auth, "_decode_workos_access_token", lambda token: {"sub": "user", "org_id": "org", "email": "u@example.com"})
    import asyncio
    result = asyncio.run(custom_auth.user_api_key_auth(None, "token"))
    assert result.user_id == "user"
    assert result.org_id == "org"
    assert result.user_email == "u@example.com"
    assert result.metadata == {"auth_provider": "workos", "workos_user_id": "user", "workos_org_id": "org"}
