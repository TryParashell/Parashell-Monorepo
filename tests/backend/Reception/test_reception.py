from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError, URLError

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

RECEPTION_DIR = Path(__file__).resolve().parents[3] / "backend" / "Reception"
sys.path.insert(0, str(RECEPTION_DIR))

import core  # noqa: E402
import main  # noqa: E402


class BytesResponse:
    def __init__(self, payload: object):
        self.payload = payload

    def read(self) -> bytes:
        if isinstance(self.payload, bytes):
            return self.payload
        return json.dumps(self.payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def _clear_hostcontrol_caches():
    for name in ("_hostcontrol_document", "_workos_client_id"):
        clear = getattr(getattr(main, name, None), "cache_clear", None)
        if callable(clear):
            clear()


@pytest.fixture(autouse=True)
def clear_hostcontrol_cache():
    _clear_hostcontrol_caches()
    yield
    _clear_hostcontrol_caches()


@pytest.fixture
def minimal_report() -> core.ReportRequest:
    return core.ReportRequest(
        title="Sketch export fails",
        category=core.IssueCategory.export,
        severity=core.IssueSeverity.high,
        summary="Exporting a sketch to STEP fails after selecting the active body.",
        actual_behavior="The operation exits with a traceback before writing a STEP file.",
    )


def make_report(**overrides) -> core.ReportRequest:
    data = {
        "title": "Boolean operation fails",
        "category": "tool_failure",
        "severity": "medium",
        "summary": "The boolean union operation fails when two selected solids overlap.",
        "actual_behavior": "The agent reports success but the model tree does not change.",
    }
    data.update(overrides)
    return core.ReportRequest.model_validate(data)


@pytest.mark.parametrize(
    ("category", "expected"),
    [(category, f"category:{category.value}") for category in core.IssueCategory],
)
def test_category_labels_cover_every_issue_category(category, expected):
    assert core._category_labels(category) == expected


@pytest.mark.parametrize(
    ("severity", "expected"),
    [(severity, f"severity:{severity.value}") for severity in core.IssueSeverity],
)
def test_severity_labels_cover_every_issue_severity(severity, expected):
    assert core._severity_labels(severity) == expected


@pytest.mark.parametrize("title", ["abcd", "x" * 121])
def test_report_request_rejects_title_length_boundaries(title):
    with pytest.raises(ValidationError):
        make_report(title=title)


@pytest.mark.parametrize("summary", ["short", "x" * 2001])
def test_report_request_rejects_summary_length_boundaries(summary):
    with pytest.raises(ValidationError):
        make_report(summary=summary)


@pytest.mark.parametrize("actual_behavior", ["too short", "x" * 2001])
def test_report_request_rejects_actual_behavior_length_boundaries(actual_behavior):
    with pytest.raises(ValidationError):
        make_report(actual_behavior=actual_behavior)


@pytest.mark.parametrize("field", ["document_name", "active_object"])
def test_document_context_rejects_long_names(field):
    with pytest.raises(ValidationError):
        core.DocumentContext.model_validate({field: "x" * 201})


@pytest.mark.parametrize("object_count", [-1, 1_000_001])
def test_document_context_rejects_object_count_bounds(object_count):
    with pytest.raises(ValidationError):
        core.DocumentContext(object_count=object_count)


@pytest.mark.parametrize(
    "extra", [{"unexpected": True}, {"document_context": {"extra": "nope"}}]
)
def test_models_forbid_unknown_fields(extra):
    data = {
        "title": "Unknown fields fail",
        "category": "other",
        "severity": "low",
        "summary": "This payload includes data that Reception should not accept.",
        "actual_behavior": "The model validator should reject all unexpected fields.",
    }
    data.update(extra)
    with pytest.raises(ValidationError):
        core.ReportRequest.model_validate(data)


def test_normalized_steps_returns_empty_list_when_missing(minimal_report):
    assert minimal_report.normalized_steps() == []


def test_normalized_steps_trims_entries():
    report = make_report(reproduction_steps=["  open file  ", "run export"])
    assert report.normalized_steps() == ["open file", "run export"]


@pytest.mark.parametrize("steps", [[""], ["   "]])
def test_normalized_steps_rejects_empty_entries(steps):
    report = make_report(reproduction_steps=steps)
    with pytest.raises(core.ReportError) as exc:
        report.normalized_steps()
    assert exc.value.status_code == 422
    assert "cannot be empty" in exc.value.detail


def test_normalized_steps_rejects_entries_over_500_characters():
    report = make_report(reproduction_steps=["x" * 501])
    with pytest.raises(core.ReportError) as exc:
        report.normalized_steps()
    assert exc.value.status_code == 422
    assert "500 characters" in exc.value.detail


def test_quote_block_uses_backticks_for_plain_text():
    assert core._quote_block("hello") == "```\nhello\n```"


def test_quote_block_switches_fence_when_text_contains_backticks():
    assert core._quote_block("```\nboom") == "~~~\n```\nboom\n~~~"


def test_issue_labels_adds_defaults_and_dedupes_extra_labels(minimal_report):
    assert core.issue_labels(
        minimal_report, [" triage ", "agent-report", "triage", ""]
    ) == [
        "agent-report",
        "category:export",
        "severity:high",
        "triage",
    ]


def test_render_issue_includes_required_sections(minimal_report):
    title, body = core.render_issue(minimal_report, "dev@example.com", "user_123")
    assert title == "[Agent Report] Sketch export fails"
    assert "## Reporter" in body
    assert "dev@example.com" in body
    assert "`user_123`" in body
    assert "## Classification" in body
    assert "## Summary" in body
    assert "## Actual behavior" in body


def test_render_issue_includes_optional_sections():
    report = make_report(
        expected_behavior="A single fused solid should be created in the active document.",
        reproduction_steps=["Open document", "Run boolean union"],
        tool_name="Boolean Union",
        parashell_version="2026.7.10",
        document_context={
            "document_name": "assembly.FCStd",
            "active_object": "Body",
            "object_count": 4,
            "units": "mm",
        },
        error_details="Traceback: boom",
        agent_assessment="The agent believes the tool failed after selection validation.",
    )
    _, body = core.render_issue(report, None, "user_123")
    for expected in [
        "unavailable",
        "Parashell build",
        "Tool / operation",
        "## Expected behavior",
        "1. Open document",
        "## Document context",
        "assembly.FCStd",
        "## Error details",
        "## Agent assessment",
    ]:
        assert expected in body


def test_resolve_reporter_email_prefers_claim_email_without_network(monkeypatch):
    def fail_urlopen(*args, **kwargs):
        raise AssertionError("network should not be called")

    monkeypatch.setattr(core, "urlopen", fail_urlopen)
    assert (
        core.resolve_reporter_email({"email": " dev@example.com "}, "u", "key")
        == "dev@example.com"
    )


@pytest.mark.parametrize("claims", [{}, {"email": "not-an-email"}, {"email": 123}])
def test_resolve_reporter_email_returns_none_without_api_key(claims):
    assert core.resolve_reporter_email(claims, "u", None) is None


def test_resolve_reporter_email_fetches_workos_user(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["auth"] = request.headers["Authorization"]
        captured["timeout"] = timeout
        return BytesResponse({"email": "api@example.com"})

    monkeypatch.setattr(core, "urlopen", fake_urlopen)
    assert core.resolve_reporter_email({}, "user_123", "secret") == "api@example.com"
    assert captured == {
        "url": "https://api.workos.com/user_management/users/user_123",
        "auth": "Bearer secret",
        "timeout": 15,
    }


@pytest.mark.parametrize("payload", [{"email": "bad"}, [], b"not json"])
def test_resolve_reporter_email_ignores_bad_workos_payloads(monkeypatch, payload):
    monkeypatch.setattr(core, "urlopen", lambda *args, **kwargs: BytesResponse(payload))
    assert core.resolve_reporter_email({}, "user_123", "secret") is None


@pytest.mark.parametrize(
    "error", [URLError("down"), OSError("down"), ValueError("bad")]
)
def test_resolve_reporter_email_ignores_workos_lookup_errors(monkeypatch, error):
    def fake_urlopen(*args, **kwargs):
        raise error

    monkeypatch.setattr(core, "urlopen", fake_urlopen)
    assert core.resolve_reporter_email({}, "user_123", "secret") is None


def test_create_github_issue_posts_expected_payload(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["method"] = request.get_method()
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["auth"] = request.headers["Authorization"]
        captured["timeout"] = timeout
        return BytesResponse({"number": 42, "html_url": "https://github.test/issue/42"})

    monkeypatch.setattr(core, "urlopen", fake_urlopen)
    result = core.create_github_issue(
        "owner/repo", "ghs_token", "Title", "Body", ["bug"]
    )
    assert result.issue_number == 42
    assert result.issue_url == "https://github.test/issue/42"
    assert result.reporter_email is None
    assert captured["url"] == "https://api.github.com/repos/owner/repo/issues"
    assert captured["method"] == "POST"
    assert captured["payload"] == {"title": "Title", "body": "Body", "labels": ["bug"]}
    assert captured["auth"] == "Bearer ghs_token"
    assert captured["timeout"] == 15


@pytest.mark.parametrize(
    ("code", "detail"),
    [
        (401, "not authorized"),
        (403, "not authorized"),
        (404, "repository was not found"),
        (500, "GitHub rejected"),
    ],
)
def test_create_github_issue_maps_http_errors(monkeypatch, code, detail):
    def fake_urlopen(*args, **kwargs):
        raise HTTPError("url", code, "err", {}, None)

    monkeypatch.setattr(core, "urlopen", fake_urlopen)
    with pytest.raises(core.ReportError) as exc:
        core.create_github_issue("owner/repo", "token", "Title", "Body", [])
    assert exc.value.status_code == 502
    assert detail in exc.value.detail


@pytest.mark.parametrize(
    "error", [URLError("down"), OSError("down"), ValueError("bad")]
)
def test_create_github_issue_maps_transport_and_json_errors(monkeypatch, error):
    def fake_urlopen(*args, **kwargs):
        raise error

    monkeypatch.setattr(core, "urlopen", fake_urlopen)
    with pytest.raises(core.ReportError, match="failed to reach GitHub"):
        core.create_github_issue("owner/repo", "token", "Title", "Body", [])


@pytest.mark.parametrize(
    "payload", [{"number": "42", "html_url": "url"}, {"number": 42}, []]
)
def test_create_github_issue_rejects_unexpected_response(monkeypatch, payload):
    monkeypatch.setattr(core, "urlopen", lambda *args, **kwargs: BytesResponse(payload))
    with pytest.raises(core.ReportError, match="unexpected response"):
        core.create_github_issue("owner/repo", "token", "Title", "Body", [])


@pytest.mark.parametrize("value", [None, "", "   "])
def test_require_env_rejects_missing_values(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("MISSING_ENV", raising=False)
    else:
        monkeypatch.setenv("MISSING_ENV", value)
    with pytest.raises(RuntimeError, match="missing required environment variable"):
        main._require_env("MISSING_ENV")


def test_require_env_returns_present_value(monkeypatch):
    monkeypatch.setenv("PRESENT_ENV", "value")
    assert main._require_env("PRESENT_ENV") == "value"


@pytest.mark.parametrize(
    ("value", "expected"),
    [(None, frozenset()), ("", frozenset()), (" a, b ,,a ", frozenset({"a", "b"}))],
)
def test_split_csv(value, expected):
    assert main._split_csv(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [(" https://issuer/ ", "https://issuer"), ("issuer", "issuer")],
)
def test_normalize_issuer(value, expected):
    assert main._normalize_issuer(value) == expected


def test_bearer_token_extracts_token():
    request = SimpleNamespace(headers={"authorization": "Bearer abc.def"})
    assert main._bearer_token(request) == "abc.def"


@pytest.mark.parametrize("header", [None, "", "Basic abc", "Bearer   "])
def test_bearer_token_rejects_missing_or_wrong_scheme(header):
    headers = {} if header is None else {"authorization": header}
    with pytest.raises(Exception) as exc:
        main._bearer_token(SimpleNamespace(headers=headers))
    assert getattr(exc.value, "status_code") == 401


def test_hostcontrol_document_fetches_and_caches(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append((request.full_url, request.headers["X-parashell-d-id"], timeout))
        return BytesResponse({"schema": 1, "services": {}})

    monkeypatch.setenv("HOSTCONTROL_URL", "https://host.test/a.json")
    monkeypatch.setattr(main, "urlopen", fake_urlopen)
    assert main._hostcontrol_document() == {"schema": 1, "services": {}}
    assert main._hostcontrol_document() == {"schema": 1, "services": {}}
    assert calls == [("https://host.test/a.json", "backend-reception", 10)]


@pytest.mark.parametrize("payload", [{"schema": 2}, [], b"not json"])
def test_hostcontrol_document_rejects_bad_payloads(monkeypatch, payload):
    monkeypatch.setattr(main, "urlopen", lambda *args, **kwargs: BytesResponse(payload))
    with pytest.raises(RuntimeError, match="HostControl"):
        main._hostcontrol_document()


@pytest.mark.parametrize(
    "error", [URLError("down"), OSError("down"), ValueError("bad")]
)
def test_hostcontrol_document_maps_fetch_errors(monkeypatch, error):
    def fake_urlopen(*args, **kwargs):
        raise error

    monkeypatch.setattr(main, "urlopen", fake_urlopen)
    with pytest.raises(RuntimeError, match="HostControl is unavailable"):
        main._hostcontrol_document()


@pytest.mark.parametrize(
    ("document", "message"),
    [
        ({"schema": 1}, "missing services"),
        ({"schema": 1, "services": {}}, "no service wos"),
        ({"schema": 1, "services": {"wos": {}}}, "no extra_data"),
        ({"schema": 1, "services": {"wos": {"extra_data": {}}}}, "has no client_id"),
    ],
)
def test_hostcontrol_extra_validates_shape(monkeypatch, document, message):
    monkeypatch.setattr(main, "_hostcontrol_document", lambda: document)
    with pytest.raises(RuntimeError, match=message):
        main._hostcontrol_extra("wos", "client_id")


def test_hostcontrol_extra_returns_stripped_value(monkeypatch):
    monkeypatch.setattr(
        main,
        "_hostcontrol_document",
        lambda: {
            "schema": 1,
            "services": {"wos": {"extra_data": {"client_id": " client_123 "}}},
        },
    )
    assert main._hostcontrol_extra("wos", "client_id") == "client_123"


def test_settings_loads_environment_and_hostcontrol(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", " token ")
    monkeypatch.setenv("GITHUB_REPO", " owner/repo/ ")
    monkeypatch.setenv("WORKOS_API_KEY", " workos ")
    monkeypatch.setenv("RECEPTION_ISSUE_LABELS", " zeta, alpha ")
    monkeypatch.setenv("RECEPTION_ALLOWED_USERS", " user_a,user_b ")
    monkeypatch.setenv("WORKOS_JWKS_URL", " https://jwks.test ")
    monkeypatch.setenv("WORKOS_JWT_ISSUER", " https://issuer.test ")
    monkeypatch.setenv("WORKOS_JWT_AUDIENCE", " aud ")
    monkeypatch.setattr(main, "_workos_client_id", lambda: "client_123")
    settings = main.Settings()
    assert settings.github_token == "token"
    assert settings.github_repo == "owner/repo"
    assert settings.workos_api_key == "workos"
    assert settings.extra_labels == ["alpha", "zeta"]
    assert settings.allowed_users == frozenset({"user_a", "user_b"})
    assert settings.workos_client_id == "client_123"
    assert settings.workos_jwks_url == "https://jwks.test"
    assert settings.workos_issuer == "https://issuer.test"
    assert settings.workos_audience == "aud"


def test_settings_rejects_bad_github_repo(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "token")
    monkeypatch.setenv("GITHUB_REPO", "repo-only")
    monkeypatch.setattr(main, "_workos_client_id", lambda: "client")
    with pytest.raises(RuntimeError, match="owner/name"):
        main.Settings()


def test_verify_workos_token_accepts_valid_claims():
    request = SimpleNamespace(
        headers={"authorization": "Bearer token"},
        app=SimpleNamespace(
            state=SimpleNamespace(
                jwks_client=SimpleNamespace(
                    get_signing_key_from_jwt=lambda token: SimpleNamespace(key="key")
                )
            )
        ),
    )
    settings = SimpleNamespace(
        workos_audience="aud", workos_issuer="https://issuer", workos_client_id="client"
    )

    def fake_decode(*args, **kwargs):
        return {"sub": "user", "iss": "https://issuer/", "client_id": "client"}

    original = main.jwt.decode
    main.jwt.decode = fake_decode
    try:
        assert main._verify_workos_token(request, settings)["sub"] == "user"
    finally:
        main.jwt.decode = original


@pytest.mark.parametrize(
    "claims",
    [
        {"sub": "user", "iss": "https://wrong", "client_id": "client"},
        {"sub": "user", "iss": "https://issuer", "client_id": "other"},
        {"iss": "https://issuer", "client_id": "client"},
        {"sub": "", "iss": "https://issuer", "client_id": "client"},
    ],
)
def test_verify_workos_token_rejects_bad_claims(claims):
    request = SimpleNamespace(
        headers={"authorization": "Bearer token"},
        app=SimpleNamespace(
            state=SimpleNamespace(
                jwks_client=SimpleNamespace(
                    get_signing_key_from_jwt=lambda token: SimpleNamespace(key="key")
                )
            )
        ),
    )
    settings = SimpleNamespace(
        workos_audience="aud", workos_issuer="https://issuer", workos_client_id="client"
    )
    original = main.jwt.decode
    main.jwt.decode = lambda *args, **kwargs: claims
    try:
        with pytest.raises(Exception) as exc:
            main._verify_workos_token(request, settings)
        assert getattr(exc.value, "status_code") == 401
    finally:
        main.jwt.decode = original


def test_healthz_endpoint():
    client = TestClient(main.app)
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_report_endpoint_creates_issue(monkeypatch):
    main.app.state.settings = SimpleNamespace(
        allowed_users=frozenset({"user_123"}),
        workos_api_key="workos",
        github_repo="owner/repo",
        github_token="token",
        extra_labels=["triage"],
    )
    monkeypatch.setattr(
        main,
        "_verify_workos_token",
        lambda request, settings: {"sub": "user_123", "email": "u@example.com"},
    )
    monkeypatch.setattr(
        main, "resolve_reporter_email", lambda claims, user_id, key: "u@example.com"
    )
    monkeypatch.setattr(
        main,
        "create_github_issue",
        lambda *args: core.ReportResult(
            issue_number=7, issue_url="https://issue", reporter_email=None
        ),
    )
    client = TestClient(main.app)
    response = client.put(
        "/report",
        headers={"authorization": "Bearer token"},
        json={
            "title": "Export command fails",
            "category": "export",
            "severity": "high",
            "summary": "Exporting the currently active body fails before the file is written.",
            "actual_behavior": "Reception should file this issue with a successful mock GitHub response.",
        },
    )
    assert response.status_code == 200
    assert response.json() == {
        "issue_number": 7,
        "issue_url": "https://issue",
        "reporter_email": "u@example.com",
    }


def test_report_endpoint_rejects_disallowed_user(monkeypatch):
    main.app.state.settings = SimpleNamespace(allowed_users=frozenset({"allowed"}))
    monkeypatch.setattr(
        main, "_verify_workos_token", lambda request, settings: {"sub": "blocked"}
    )
    client = TestClient(main.app)
    response = client.put(
        "/report",
        headers={"authorization": "Bearer token"},
        json={
            "title": "Export command fails",
            "category": "export",
            "severity": "high",
            "summary": "Exporting the currently active body fails before the file is written.",
            "actual_behavior": "Reception should reject this user before filing anything externally.",
        },
    )
    assert response.status_code == 403


def test_report_endpoint_maps_github_report_errors(monkeypatch):
    main.app.state.settings = SimpleNamespace(
        allowed_users=frozenset(),
        workos_api_key=None,
        github_repo="owner/repo",
        github_token="token",
        extra_labels=[],
    )
    monkeypatch.setattr(
        main, "_verify_workos_token", lambda request, settings: {"sub": "user_123"}
    )
    monkeypatch.setattr(
        main, "resolve_reporter_email", lambda claims, user_id, key: None
    )

    def fail_issue(*args):
        raise core.ReportError(502, "failed to reach GitHub")

    monkeypatch.setattr(main, "create_github_issue", fail_issue)
    client = TestClient(main.app)
    response = client.put(
        "/report",
        headers={"authorization": "Bearer token"},
        json={
            "title": "Export command fails",
            "category": "export",
            "severity": "high",
            "summary": "Exporting the currently active body fails before the file is written.",
            "actual_behavior": "Reception should map downstream GitHub failures to HTTP errors.",
        },
    )
    assert response.status_code == 502
    assert response.json()["detail"] == "failed to reach GitHub"


def valid_report_payload(**overrides):
    payload = {
        "title": "Meshing operation fails",
        "category": "tool_failure",
        "severity": "critical",
        "summary": "Meshing the active body fails after the agent selects the requested geometry.",
        "actual_behavior": "The report endpoint should convert this payload into a GitHub issue.",
        "expected_behavior": "The mesh should be generated and saved without an exception.",
        "reproduction_steps": ["Open the sample document", "Run the mesh command"],
        "tool_name": "Mesh Generator",
        "parashell_version": "2026.07.10",
        "document_context": {
            "document_name": "sample.FCStd",
            "active_object": "Body001",
            "object_count": 3,
            "units": "mm",
        },
        "error_details": "RuntimeError: mesh kernel failed",
        "agent_assessment": "The agent narrowed the failure down to the meshing operation.",
    }
    payload.update(overrides)
    return payload


def install_report_route_fakes(
    monkeypatch,
    *,
    claims=None,
    reporter_email="reporter@example.com",
    issue_result=None,
):
    main.app.state.settings = SimpleNamespace(
        allowed_users=frozenset(),
        workos_api_key="workos_key",
        github_repo="owner/repo",
        github_token="github_token",
        extra_labels=["customer-report", "priority-review"],
    )
    monkeypatch.setattr(
        main,
        "_verify_workos_token",
        lambda request, settings: claims
        or {"sub": "user_123", "email": reporter_email},
    )
    monkeypatch.setattr(
        main, "resolve_reporter_email", lambda claims, user_id, key: reporter_email
    )
    captured = {}

    def fake_create_github_issue(repo, token, title, body, labels):
        captured.update(
            {
                "repo": repo,
                "token": token,
                "title": title,
                "body": body,
                "labels": labels,
            }
        )
        return issue_result or core.ReportResult(
            issue_number=99,
            issue_url="https://github.test/issues/99",
            reporter_email=None,
        )

    monkeypatch.setattr(main, "create_github_issue", fake_create_github_issue)
    return captured


def test_report_endpoint_sends_rich_github_issue_payload(monkeypatch):
    captured = install_report_route_fakes(monkeypatch)
    response = TestClient(main.app).put(
        "/report",
        headers={"authorization": "Bearer token"},
        json=valid_report_payload(),
    )
    assert response.status_code == 200
    assert response.json() == {
        "issue_number": 99,
        "issue_url": "https://github.test/issues/99",
        "reporter_email": "reporter@example.com",
    }
    assert captured["repo"] == "owner/repo"
    assert captured["token"] == "github_token"
    assert captured["title"] == "[Agent Report] Meshing operation fails"
    assert captured["labels"] == [
        "agent-report",
        "category:tool_failure",
        "severity:critical",
        "customer-report",
        "priority-review",
    ]
    for expected in [
        "reporter@example.com",
        "`user_123`",
        "Meshing the active body fails",
        "The report endpoint should convert",
        "The mesh should be generated",
        "1. Open the sample document",
        "2. Run the mesh command",
        "sample.FCStd",
        "Body001",
        "Object count:** 3",
        "RuntimeError: mesh kernel failed",
        "The agent narrowed the failure",
    ]:
        assert expected in captured["body"]


@pytest.mark.parametrize(
    ("payload_update", "expected_detail"),
    [
        ({"title": "bad"}, "String should have at least 5 characters"),
        ({"category": "unknown"}, "Input should be"),
        ({"severity": "urgent"}, "Input should be"),
        ({"document_context": {"object_count": -1}}, "greater than or equal to 0"),
        ({"reproduction_steps": [""]}, "reproduction_steps entries cannot be empty"),
        (
            {"reproduction_steps": ["x" * 501]},
            "each reproduction step must be 500 characters or fewer",
        ),
    ],
)
def test_report_endpoint_rejects_bad_payloads_before_github(
    monkeypatch, payload_update, expected_detail
):
    captured = install_report_route_fakes(monkeypatch)
    payload = valid_report_payload()
    payload.update(payload_update)
    response = TestClient(main.app).put(
        "/report",
        headers={"authorization": "Bearer token"},
        json=payload,
    )
    assert response.status_code == 422
    assert expected_detail in response.text
    assert captured == {}


def test_report_endpoint_auth_failure_stops_before_email_and_github(monkeypatch):
    main.app.state.settings = SimpleNamespace(allowed_users=frozenset())

    def reject_token(request, settings):
        raise main._auth_error("invalid bearer token")

    def fail_if_called(*args, **kwargs):
        raise AssertionError("downstream integrations must not run after auth failure")

    monkeypatch.setattr(main, "_verify_workos_token", reject_token)
    monkeypatch.setattr(main, "resolve_reporter_email", fail_if_called)
    monkeypatch.setattr(main, "create_github_issue", fail_if_called)
    response = TestClient(main.app).put(
        "/report",
        headers={"authorization": "Bearer token"},
        json=valid_report_payload(),
    )
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == 'Bearer realm="parashell"'


def test_report_endpoint_uses_workos_email_fallback_when_claim_has_no_email(
    monkeypatch,
):
    captured = install_report_route_fakes(
        monkeypatch,
        claims={"sub": "user_without_email"},
        reporter_email="fallback@example.com",
    )
    response = TestClient(main.app).put(
        "/report",
        headers={"authorization": "Bearer token"},
        json=valid_report_payload(),
    )
    assert response.status_code == 200
    assert response.json()["reporter_email"] == "fallback@example.com"
    assert "fallback@example.com" in captured["body"]
    assert "`user_without_email`" in captured["body"]


def test_report_endpoint_omits_duplicate_configured_labels(monkeypatch):
    captured = install_report_route_fakes(monkeypatch)
    main.app.state.settings.extra_labels = [
        "agent-report",
        " category:tool_failure ",
        "ops",
    ]
    response = TestClient(main.app).put(
        "/report",
        headers={"authorization": "Bearer token"},
        json=valid_report_payload(),
    )
    assert response.status_code == 200
    assert captured["labels"] == [
        "agent-report",
        "category:tool_failure",
        "severity:critical",
        "ops",
    ]


def make_route_settings(**overrides):
    settings = SimpleNamespace(
        allowed_users=frozenset(),
        workos_api_key=None,
        github_repo="owner/repo",
        github_token="github_token",
        extra_labels=[],
        workos_audience="parashell-audience",
        workos_issuer="https://issuer.test",
        workos_client_id="client_123",
    )
    for key, value in overrides.items():
        setattr(settings, key, value)
    return settings


def install_real_auth_route_state(monkeypatch, *, claims, settings=None):
    main.app.state.settings = settings or make_route_settings()
    main.app.state.jwks_client = SimpleNamespace(
        get_signing_key_from_jwt=lambda token: SimpleNamespace(key="public-key")
    )
    monkeypatch.setattr(main.jwt, "decode", lambda *args, **kwargs: claims)


def test_verify_workos_token_passes_expected_jwt_decode_options(monkeypatch):
    request = SimpleNamespace(
        headers={"authorization": "Bearer signed.jwt"},
        app=SimpleNamespace(
            state=SimpleNamespace(
                jwks_client=SimpleNamespace(
                    get_signing_key_from_jwt=lambda token: SimpleNamespace(
                        key="public-key"
                    )
                )
            )
        ),
    )
    settings = make_route_settings()
    captured = {}

    def fake_decode(token, key, **kwargs):
        captured.update({"token": token, "key": key, **kwargs})
        return {
            "sub": "user_123",
            "iss": "https://issuer.test/",
            "client_id": "client_123",
        }

    monkeypatch.setattr(main.jwt, "decode", fake_decode)
    assert main._verify_workos_token(request, settings)["sub"] == "user_123"
    assert captured["token"] == "signed.jwt"
    assert captured["key"] == "public-key"
    assert captured["algorithms"] == ["RS256"]
    assert captured["audience"] == "parashell-audience"
    assert captured["leeway"] == 10
    assert captured["options"] == {"require": ["exp", "sub"], "verify_aud": True}


def test_verify_workos_token_disables_audience_check_when_not_configured(monkeypatch):
    request = SimpleNamespace(
        headers={"authorization": "Bearer signed.jwt"},
        app=SimpleNamespace(
            state=SimpleNamespace(
                jwks_client=SimpleNamespace(
                    get_signing_key_from_jwt=lambda token: SimpleNamespace(
                        key="public-key"
                    )
                )
            )
        ),
    )
    settings = make_route_settings(workos_audience="")
    captured = {}

    def fake_decode(token, key, **kwargs):
        captured.update(kwargs)
        return {
            "sub": "user_123",
            "iss": "https://issuer.test",
            "client_id": "client_123",
        }

    monkeypatch.setattr(main.jwt, "decode", fake_decode)
    main._verify_workos_token(request, settings)
    assert captured["audience"] is None
    assert captured["options"]["verify_aud"] is False


def test_report_endpoint_real_auth_rejects_missing_bearer_before_downstream(
    monkeypatch,
):
    install_real_auth_route_state(
        monkeypatch,
        claims={
            "sub": "user_123",
            "iss": "https://issuer.test",
            "client_id": "client_123",
        },
    )

    def fail_if_called(*args, **kwargs):
        raise AssertionError(
            "downstream integrations must not run without a bearer token"
        )

    monkeypatch.setattr(main, "resolve_reporter_email", fail_if_called)
    monkeypatch.setattr(main, "create_github_issue", fail_if_called)
    response = TestClient(main.app).put("/report", json=valid_report_payload())
    assert response.status_code == 401
    assert response.json()["detail"] == "missing bearer token"


def test_report_endpoint_real_auth_rejects_unexpected_issuer_before_github(monkeypatch):
    install_real_auth_route_state(
        monkeypatch,
        claims={
            "sub": "user_123",
            "iss": "https://evil.example",
            "client_id": "client_123",
        },
    )
    monkeypatch.setattr(
        main, "resolve_reporter_email", lambda *args: "reporter@example.com"
    )

    def fail_if_called(*args, **kwargs):
        raise AssertionError(
            "GitHub must not be called for a token from the wrong issuer"
        )

    monkeypatch.setattr(main, "create_github_issue", fail_if_called)
    response = TestClient(main.app).put(
        "/report",
        headers={"authorization": "Bearer signed.jwt"},
        json=valid_report_payload(),
    )
    assert response.status_code == 401
    assert (
        response.json()["detail"] == "bearer token was issued by an unexpected issuer"
    )


def test_report_endpoint_real_auth_rejects_unallowed_subject_before_email_lookup(
    monkeypatch,
):
    install_real_auth_route_state(
        monkeypatch,
        settings=make_route_settings(allowed_users=frozenset({"allowed_user"})),
        claims={
            "sub": "blocked_user",
            "iss": "https://issuer.test",
            "client_id": "client_123",
        },
    )

    def fail_if_called(*args, **kwargs):
        raise AssertionError(
            "email and GitHub integrations must not run for a disallowed subject"
        )

    monkeypatch.setattr(main, "resolve_reporter_email", fail_if_called)
    monkeypatch.setattr(main, "create_github_issue", fail_if_called)
    response = TestClient(main.app).put(
        "/report",
        headers={"authorization": "Bearer signed.jwt"},
        json=valid_report_payload(),
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "user is not permitted to report"


def test_report_endpoint_real_auth_allows_valid_subject_and_sets_reporter_email(
    monkeypatch,
):
    install_real_auth_route_state(
        monkeypatch,
        settings=make_route_settings(
            allowed_users=frozenset({"user_123"}), extra_labels=["ops"]
        ),
        claims={
            "sub": "user_123",
            "iss": "https://issuer.test",
            "client_id": "client_123",
        },
    )
    monkeypatch.setattr(
        main,
        "resolve_reporter_email",
        lambda claims, user_id, key: "looked-up@example.com",
    )
    captured = {}

    def fake_create_github_issue(repo, token, title, body, labels):
        captured.update(
            {
                "repo": repo,
                "token": token,
                "title": title,
                "body": body,
                "labels": labels,
            }
        )
        return core.ReportResult(
            issue_number=5,
            issue_url="https://github.test/issues/5",
            reporter_email=None,
        )

    monkeypatch.setattr(main, "create_github_issue", fake_create_github_issue)
    response = TestClient(main.app).put(
        "/report",
        headers={"authorization": "Bearer signed.jwt"},
        json=valid_report_payload(category="performance", severity="low"),
    )
    assert response.status_code == 200
    assert response.json()["reporter_email"] == "looked-up@example.com"
    assert captured["labels"] == [
        "agent-report",
        "category:performance",
        "severity:low",
        "ops",
    ]
    assert "looked-up@example.com" in captured["body"]


def test_create_github_issue_sets_required_github_headers(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["headers"] = dict(request.header_items())
        return BytesResponse(
            {"number": 101, "html_url": "https://github.test/issues/101"}
        )

    monkeypatch.setattr(core, "urlopen", fake_urlopen)
    core.create_github_issue("owner/repo", "token", "Title", "Body", ["agent-report"])
    assert captured["headers"]["Accept"] == "application/vnd.github+json"
    assert captured["headers"]["X-github-api-version"] == "2022-11-28"
    assert captured["headers"]["Content-type"] == "application/json"
    assert captured["headers"]["User-agent"] == "PS-Reception/0.1.0"


def test_resolve_reporter_email_sets_required_workos_headers(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["headers"] = dict(request.header_items())
        captured["method"] = request.get_method()
        return BytesResponse({"email": "fallback@example.com"})

    monkeypatch.setattr(core, "urlopen", fake_urlopen)
    assert (
        core.resolve_reporter_email({}, "user_abc", "workos_secret")
        == "fallback@example.com"
    )
    assert captured["method"] == "GET"
    assert captured["headers"]["Authorization"] == "Bearer workos_secret"
    assert captured["headers"]["Accept"] == "application/json"
    assert captured["headers"]["User-agent"] == "PS-Reception/0.1.0"


def test_lifespan_initializes_settings_and_jwks_client(monkeypatch):
    created_jwks_urls = []

    class FakeJwksClient:
        def __init__(self, url):
            created_jwks_urls.append(url)

    monkeypatch.setenv("GITHUB_TOKEN", "github_token")
    monkeypatch.setenv("GITHUB_REPO", "owner/repo")
    monkeypatch.setenv("RECEPTION_ISSUE_LABELS", "triage, ops")
    monkeypatch.setattr(main, "_workos_client_id", lambda: "client_from_hostcontrol")
    monkeypatch.setattr(main.jwt, "PyJWKClient", FakeJwksClient)

    async def exercise_lifespan():
        async with main.lifespan(main.app):
            assert main.app.state.settings.github_repo == "owner/repo"
            assert main.app.state.settings.extra_labels == ["ops", "triage"]
            assert main.app.state.settings.workos_client_id == "client_from_hostcontrol"
            assert created_jwks_urls == [
                "https://api.workos.com/sso/jwks/client_from_hostcontrol"
            ]
            assert isinstance(main.app.state.jwks_client, FakeJwksClient)

    import asyncio

    asyncio.run(exercise_lifespan())


def test_report_endpoint_real_auth_maps_jwt_decode_failure_to_401(monkeypatch):
    main.app.state.settings = make_route_settings()
    main.app.state.jwks_client = SimpleNamespace(
        get_signing_key_from_jwt=lambda token: SimpleNamespace(key="public-key")
    )

    def reject_decode(*args, **kwargs):
        raise main.jwt.InvalidTokenError("bad token")

    def fail_if_called(*args, **kwargs):
        raise AssertionError("downstream integrations must not run for invalid JWTs")

    monkeypatch.setattr(main.jwt, "decode", reject_decode)
    monkeypatch.setattr(main, "resolve_reporter_email", fail_if_called)
    monkeypatch.setattr(main, "create_github_issue", fail_if_called)
    response = TestClient(main.app).put(
        "/report",
        headers={"authorization": "Bearer invalid.jwt"},
        json=valid_report_payload(),
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "invalid bearer token"
