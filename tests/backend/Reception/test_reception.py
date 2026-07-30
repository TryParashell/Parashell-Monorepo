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

TEST_DSN = "https://public_key@o1.ingest.us.sentry.io/4501"
TEST_ENVELOPE_URL = "https://o1.ingest.us.sentry.io/api/4501/envelope/"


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
def sentry_target() -> core.SentryTarget:
    return core.parse_sentry_dsn(TEST_DSN)


@pytest.fixture
def minimal_report() -> core.ReportRequest:
    return core.ReportRequest(
        title="Sketch export fails",
        category=core.IssueCategory.export,
        severity=core.IssueSeverity.high,
        summary="Exporting a sketch to STEP fails after selecting the active body.",
        actual_behavior="The operation exits with a traceback before writing a STEP file.",
    )


@pytest.fixture
def minimal_feature() -> core.FeatureRequest:
    return core.FeatureRequest(
        title="Add pattern along path",
        area=core.FeatureArea.modeling,
        impact=core.FeatureImpact.major,
        summary="Allow patterning a feature along an arbitrary sketch path.",
        problem="Repeating features along curves has to be scripted by hand today.",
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


def make_feature(**overrides) -> core.FeatureRequest:
    data = {
        "title": "Add pattern along path",
        "area": "modeling",
        "impact": "major",
        "summary": "Allow patterning a feature along an arbitrary sketch path.",
        "problem": "Repeating features along curves has to be scripted by hand today.",
    }
    data.update(overrides)
    return core.FeatureRequest.model_validate(data)


@pytest.mark.parametrize(
    ("severity", "expected"),
    [
        (core.IssueSeverity.low, "info"),
        (core.IssueSeverity.medium, "warning"),
        (core.IssueSeverity.high, "error"),
        (core.IssueSeverity.critical, "fatal"),
    ],
)
def test_issue_level_maps_every_severity(severity, expected):
    assert core.issue_level(severity) == expected


def test_issue_level_covers_every_issue_severity():
    for severity in core.IssueSeverity:
        assert core.issue_level(severity) in {"info", "warning", "error", "fatal"}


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


def test_normalized_use_cases_returns_empty_list_when_missing(minimal_feature):
    assert minimal_feature.normalized_use_cases() == []


@pytest.mark.parametrize("use_cases", [[""], ["   "]])
def test_normalized_use_cases_rejects_empty_entries(use_cases):
    request = make_feature(use_cases=use_cases)
    with pytest.raises(core.ReportError) as exc:
        request.normalized_use_cases()
    assert exc.value.status_code == 422
    assert "cannot be empty" in exc.value.detail


def test_normalized_use_cases_rejects_entries_over_500_characters():
    request = make_feature(use_cases=["x" * 501])
    with pytest.raises(core.ReportError) as exc:
        request.normalized_use_cases()
    assert exc.value.status_code == 422
    assert "500 characters" in exc.value.detail


@pytest.mark.parametrize(
    ("dsn", "envelope_url", "public_key", "project_id"),
    [
        (
            "https://abc@o1.ingest.us.sentry.io/4501",
            "https://o1.ingest.us.sentry.io/api/4501/envelope/",
            "abc",
            "4501",
        ),
        (
            "  https://abc@sentry.example.com/prefix/7  ",
            "https://sentry.example.com/prefix/api/7/envelope/",
            "abc",
            "7",
        ),
        (
            "http://abc:secret@localhost:9000/2",
            "http://localhost:9000/api/2/envelope/",
            "abc",
            "2",
        ),
    ],
)
def test_parse_sentry_dsn_builds_envelope_endpoint(
    dsn, envelope_url, public_key, project_id
):
    target = core.parse_sentry_dsn(dsn)
    assert target.envelope_url == envelope_url
    assert target.public_key == public_key
    assert target.project_id == project_id
    assert target.dsn == dsn.strip()


@pytest.mark.parametrize(
    ("dsn", "message"),
    [
        ("ftp://abc@sentry.io/1", "http or https"),
        ("https://sentry.io/1", "public key or host"),
        ("https://abc@sentry.io", "project id"),
    ],
)
def test_parse_sentry_dsn_rejects_malformed_values(dsn, message):
    with pytest.raises(RuntimeError, match=message):
        core.parse_sentry_dsn(dsn)


@pytest.mark.parametrize("organization_url", [None, ""])
def test_event_search_url_returns_none_without_organization(organization_url):
    assert core.event_search_url(organization_url, "abc") is None


def test_event_search_url_builds_search_link():
    assert (
        core.event_search_url("https://sentry.io/organizations/parashell/", "abc123")
        == "https://sentry.io/organizations/parashell/issues/?query=abc123"
    )


def test_build_issue_event_includes_required_attributes(minimal_report):
    event = core.build_issue_event(
        minimal_report, "dev@example.com", "user_123", {}, "production", "2026.7.10"
    )
    assert len(event["event_id"]) == 32
    assert event["event_id"] == event["event_id"].lower()
    assert event["platform"] == "other"
    assert event["level"] == "error"
    assert event["logentry"]["formatted"] == "[Agent Report] Sketch export fails"
    assert event["transaction"] == "PUT /report"
    assert event["environment"] == "production"
    assert event["release"] == "2026.7.10"
    assert event["user"] == {"id": "user_123", "email": "dev@example.com"}
    assert event["tags"]["parashell.surface"] == "reception"
    assert event["tags"]["parashell.report_kind"] == "agent_report"
    assert event["tags"]["parashell.category"] == "export"
    assert event["tags"]["parashell.severity"] == "high"
    assert event["extra"]["workos_user_id"] == "user_123"
    assert event["extra"]["reporter_email"] == "dev@example.com"
    assert event["fingerprint"] == [
        "parashell-agent-report",
        "export",
        "sketch export fails",
    ]
    assert "contexts" not in event


def test_build_issue_event_includes_optional_data():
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
    event = core.build_issue_event(report, None, "user_123", {}, "staging", None)
    assert event["extra"]["reporter_email"] == "unavailable"
    assert event["extra"]["reproduction_steps"] == [
        "Open document",
        "Run boolean union",
    ]
    assert event["extra"]["error_details"] == "Traceback: boom"
    assert event["extra"]["expected_behavior"].startswith("A single fused solid")
    assert event["extra"]["agent_assessment"].startswith("The agent believes")
    assert event["tags"]["parashell.tool"] == "Boolean Union"
    assert event["tags"]["parashell.version"] == "2026.7.10"
    assert event["contexts"]["parashell_document"] == {
        "document_name": "assembly.FCStd",
        "active_object": "Body",
        "object_count": 4,
        "units": "mm",
        "type": "parashell_document",
    }
    assert "release" not in event


def test_build_issue_event_omits_empty_document_context():
    report = make_report(document_context={})
    event = core.build_issue_event(report, None, "user_123", {}, "production", None)
    assert "contexts" not in event


def test_build_issue_event_merges_extra_tags_without_overriding(minimal_report):
    event = core.build_issue_event(
        minimal_report,
        None,
        "user_123",
        {"team": " platform ", "parashell.severity": "ignored", " ": "skip"},
        "production",
        None,
    )
    assert event["tags"]["team"] == "platform"
    assert event["tags"]["parashell.severity"] == "high"
    assert " " not in event["tags"]


def test_build_issue_event_truncates_long_tag_values():
    report = make_report(tool_name="x" * 120, parashell_version="y" * 60)
    event = core.build_issue_event(report, None, "user_123", {}, "production", None)
    assert len(event["tags"]["parashell.tool"]) <= 200
    assert len(event["tags"]["parashell.version"]) <= 200


def test_build_issue_event_rejects_invalid_reproduction_steps():
    report = make_report(reproduction_steps=["  "])
    with pytest.raises(core.ReportError):
        core.build_issue_event(report, None, "user_123", {}, "production", None)


def test_build_feature_event_includes_required_attributes(minimal_feature):
    event = core.build_feature_event(
        minimal_feature, "dev@example.com", "user_123", {}, "production", None
    )
    assert event["level"] == "info"
    assert event["logentry"]["formatted"] == "[Feature Request] Add pattern along path"
    assert event["transaction"] == "PUT /suggest"
    assert event["tags"]["parashell.report_kind"] == "feature_request"
    assert event["tags"]["parashell.area"] == "modeling"
    assert event["tags"]["parashell.impact"] == "major"
    assert event["fingerprint"] == [
        "parashell-feature-request",
        "modeling",
        "add pattern along path",
    ]
    assert event["extra"]["problem"].startswith("Repeating features")


def test_build_feature_event_includes_optional_data():
    request = make_feature(
        proposed_solution="Add a path-driven pattern feature to PartDesign.",
        use_cases=["Chain links", "Fence pickets"],
        alternatives="Scripting a loop over placements.",
        parashell_version="2026.7.10",
        agent_assessment="The agent expects heavy reuse in assembly workflows.",
    )
    event = core.build_feature_event(request, None, "user_123", {}, "production", None)
    assert event["extra"]["use_cases"] == ["Chain links", "Fence pickets"]
    assert event["extra"]["alternatives"].startswith("Scripting a loop")
    assert event["extra"]["proposed_solution"].startswith("Add a path-driven")
    assert event["extra"]["agent_assessment"].startswith("The agent expects")
    assert event["tags"]["parashell.version"] == "2026.7.10"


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


def test_build_envelope_frames_headers_and_payload(sentry_target, minimal_report):
    event = core.build_issue_event(
        minimal_report, None, "user_123", {}, "production", None
    )
    body = core.build_envelope(sentry_target, event)
    assert body.endswith(b"\n")
    lines = body.split(b"\n")
    envelope_header = json.loads(lines[0])
    item_header = json.loads(lines[1])
    payload = lines[2]
    assert envelope_header["event_id"] == event["event_id"]
    assert envelope_header["dsn"] == TEST_DSN
    assert envelope_header["sent_at"].endswith("Z")
    assert item_header["type"] == "event"
    assert item_header["content_type"] == "application/json"
    assert item_header["length"] == len(payload)
    assert json.loads(payload)["event_id"] == event["event_id"]


def test_create_sentry_event_posts_envelope(monkeypatch, sentry_target, minimal_report):
    captured = {}
    event = core.build_issue_event(
        minimal_report, None, "user_123", {}, "production", None
    )

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["method"] = request.get_method()
        captured["headers"] = dict(request.header_items())
        captured["body"] = request.data
        captured["timeout"] = timeout
        return BytesResponse({"id": event["event_id"]})

    monkeypatch.setattr(core, "urlopen", fake_urlopen)
    result = core.create_sentry_event(sentry_target, event)
    assert result.event_id == event["event_id"]
    assert result.event_url is None
    assert result.reporter_email is None
    assert captured["url"] == TEST_ENVELOPE_URL
    assert captured["method"] == "POST"
    assert captured["timeout"] == 15
    assert captured["headers"]["Content-type"] == "application/x-sentry-envelope"
    assert captured["headers"]["Accept"] == "application/json"
    assert captured["headers"]["User-agent"] == "PS-Reception/0.1.0"
    assert captured["headers"]["X-sentry-auth"] == (
        "Sentry sentry_version=7, "
        "sentry_client=PS-Reception/0.1.0, "
        "sentry_key=public_key"
    )
    header_line, item_line, payload_line = captured["body"].rstrip(b"\n").split(b"\n")
    assert json.loads(header_line)["dsn"] == TEST_DSN
    assert json.loads(item_line)["type"] == "event"
    assert json.loads(payload_line)["event_id"] == event["event_id"]


def test_create_sentry_event_prefers_server_event_id(
    monkeypatch, sentry_target, minimal_report
):
    event = core.build_issue_event(
        minimal_report, None, "user_123", {}, "production", None
    )
    monkeypatch.setattr(
        core,
        "urlopen",
        lambda *args, **kwargs: BytesResponse({"id": " server_event_id "}),
    )
    assert core.create_sentry_event(sentry_target, event).event_id == "server_event_id"


@pytest.mark.parametrize("payload", [{}, {"id": ""}, [], b"not json"])
def test_create_sentry_event_falls_back_to_local_event_id(
    monkeypatch, sentry_target, minimal_report, payload
):
    event = core.build_issue_event(
        minimal_report, None, "user_123", {}, "production", None
    )
    monkeypatch.setattr(core, "urlopen", lambda *args, **kwargs: BytesResponse(payload))
    assert core.create_sentry_event(sentry_target, event).event_id == event["event_id"]


@pytest.mark.parametrize(
    ("code", "detail"),
    [
        (401, "not authorized"),
        (403, "not authorized"),
        (404, "project was not found"),
        (413, "too large"),
        (429, "rate limiting"),
        (500, "Sentry rejected"),
    ],
)
def test_create_sentry_event_maps_http_errors(
    monkeypatch, sentry_target, minimal_report, code, detail
):
    event = core.build_issue_event(
        minimal_report, None, "user_123", {}, "production", None
    )

    def fake_urlopen(*args, **kwargs):
        raise HTTPError("url", code, "err", {}, None)

    monkeypatch.setattr(core, "urlopen", fake_urlopen)
    with pytest.raises(core.ReportError) as exc:
        core.create_sentry_event(sentry_target, event)
    assert exc.value.status_code == 502
    assert detail in exc.value.detail


@pytest.mark.parametrize("error", [URLError("down"), OSError("down")])
def test_create_sentry_event_maps_transport_errors(
    monkeypatch, sentry_target, minimal_report, error
):
    event = core.build_issue_event(
        minimal_report, None, "user_123", {}, "production", None
    )

    def fake_urlopen(*args, **kwargs):
        raise error

    monkeypatch.setattr(core, "urlopen", fake_urlopen)
    with pytest.raises(core.ReportError, match="failed to reach Sentry"):
        core.create_sentry_event(sentry_target, event)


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
    [
        (None, {}),
        ("", {}),
        ("no-equals-sign", {}),
        ("=missing-key", {}),
        ("missing-value=", {}),
        (" team = platform , tier=paid ", {"team": "platform", "tier": "paid"}),
    ],
)
def test_split_tags(value, expected):
    assert main._split_tags(value) == expected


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
    monkeypatch.setenv("SENTRY_DSN", f" {TEST_DSN} ")
    monkeypatch.setenv("SENTRY_ORGANIZATION_URL", " https://sentry.test/org/ps/ ")
    monkeypatch.setenv("SENTRY_ENVIRONMENT", " staging ")
    monkeypatch.setenv("SENTRY_RELEASE", " 2026.7.10 ")
    monkeypatch.setenv("WORKOS_API_KEY", " workos ")
    monkeypatch.setenv("RECEPTION_EVENT_TAGS", " team=platform , tier=paid ")
    monkeypatch.setenv("RECEPTION_ALLOWED_USERS", " user_a,user_b ")
    monkeypatch.setenv("WORKOS_JWKS_URL", " https://jwks.test ")
    monkeypatch.setenv("WORKOS_JWT_ISSUER", " https://issuer.test ")
    monkeypatch.setenv("WORKOS_JWT_AUDIENCE", " aud ")
    monkeypatch.setattr(main, "_workos_client_id", lambda: "client_123")
    settings = main.Settings()
    assert settings.sentry_target.envelope_url == TEST_ENVELOPE_URL
    assert settings.sentry_target.public_key == "public_key"
    assert settings.sentry_organization_url == "https://sentry.test/org/ps"
    assert settings.sentry_environment == "staging"
    assert settings.sentry_release == "2026.7.10"
    assert settings.workos_api_key == "workos"
    assert settings.extra_tags == {"team": "platform", "tier": "paid"}
    assert settings.allowed_users == frozenset({"user_a", "user_b"})
    assert settings.workos_client_id == "client_123"
    assert settings.workos_jwks_url == "https://jwks.test"
    assert settings.workos_issuer == "https://issuer.test"
    assert settings.workos_audience == "aud"


def test_settings_applies_sentry_defaults(monkeypatch):
    monkeypatch.setenv("SENTRY_DSN", TEST_DSN)
    monkeypatch.delenv("SENTRY_ORGANIZATION_URL", raising=False)
    monkeypatch.delenv("SENTRY_ENVIRONMENT", raising=False)
    monkeypatch.delenv("SENTRY_RELEASE", raising=False)
    monkeypatch.delenv("RECEPTION_EVENT_TAGS", raising=False)
    monkeypatch.setattr(main, "_workos_client_id", lambda: "client_123")
    settings = main.Settings()
    assert settings.sentry_organization_url == ""
    assert settings.sentry_environment == "production"
    assert settings.sentry_release is None
    assert settings.extra_tags == {}


def test_settings_rejects_missing_sentry_dsn(monkeypatch):
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    monkeypatch.setattr(main, "_workos_client_id", lambda: "client")
    with pytest.raises(RuntimeError, match="SENTRY_DSN"):
        main.Settings()


def test_settings_rejects_malformed_sentry_dsn(monkeypatch):
    monkeypatch.setenv("SENTRY_DSN", "https://o1.ingest.us.sentry.io/4501")
    monkeypatch.setattr(main, "_workos_client_id", lambda: "client")
    with pytest.raises(RuntimeError, match="public key or host"):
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


def make_route_settings(**overrides):
    settings = SimpleNamespace(
        allowed_users=frozenset(),
        workos_api_key=None,
        sentry_target=core.parse_sentry_dsn(TEST_DSN),
        sentry_organization_url="https://sentry.test/org/ps",
        sentry_environment="production",
        sentry_release=None,
        extra_tags={},
        workos_audience="parashell-audience",
        workos_issuer="https://issuer.test",
        workos_client_id="client_123",
    )
    for key, value in overrides.items():
        setattr(settings, key, value)
    return settings


def valid_report_payload(**overrides):
    payload = {
        "title": "Meshing operation fails",
        "category": "tool_failure",
        "severity": "critical",
        "summary": "Meshing the active body fails after the agent selects the requested geometry.",
        "actual_behavior": "The report endpoint should convert this payload into a Sentry event.",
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


def valid_feature_payload(**overrides):
    payload = {
        "title": "Add pattern along path",
        "area": "modeling",
        "impact": "major",
        "summary": "Allow patterning a feature along an arbitrary sketch path.",
        "problem": "Repeating features along curves has to be scripted by hand today.",
        "proposed_solution": "Add a path-driven pattern feature to PartDesign.",
        "use_cases": ["Chain links", "Fence pickets"],
        "alternatives": "Scripting a loop over placements.",
        "parashell_version": "2026.07.10",
        "agent_assessment": "The agent expects heavy reuse in assembly workflows.",
    }
    payload.update(overrides)
    return payload


def install_route_fakes(
    monkeypatch,
    *,
    settings=None,
    claims=None,
    reporter_email="reporter@example.com",
    event_id="0123456789abcdef0123456789abcdef",
):
    main.app.state.settings = settings or make_route_settings(
        workos_api_key="workos_key",
        extra_tags={"team": "platform"},
    )
    main.app.state.rate_limiter = None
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

    def fake_create_sentry_event(target, event):
        captured.update({"target": target, "event": event})
        return core.ReportResult(event_id=event_id, event_url=None, reporter_email=None)

    monkeypatch.setattr(main, "create_sentry_event", fake_create_sentry_event)
    return captured


def test_report_endpoint_files_sentry_event(monkeypatch):
    captured = install_route_fakes(monkeypatch)
    response = TestClient(main.app).put(
        "/report",
        headers={"authorization": "Bearer token"},
        json=valid_report_payload(),
    )
    assert response.status_code == 200
    assert response.json() == {
        "event_id": "0123456789abcdef0123456789abcdef",
        "event_url": (
            "https://sentry.test/org/ps/issues/"
            "?query=0123456789abcdef0123456789abcdef"
        ),
        "reporter_email": "reporter@example.com",
    }
    assert captured["target"].envelope_url == TEST_ENVELOPE_URL
    event = captured["event"]
    assert event["logentry"]["formatted"] == "[Agent Report] Meshing operation fails"
    assert event["level"] == "fatal"
    assert event["tags"]["parashell.category"] == "tool_failure"
    assert event["tags"]["parashell.severity"] == "critical"
    assert event["tags"]["parashell.tool"] == "Mesh Generator"
    assert event["tags"]["team"] == "platform"
    assert event["extra"]["reporter_email"] == "reporter@example.com"
    assert event["extra"]["workos_user_id"] == "user_123"
    assert event["extra"]["reproduction_steps"] == [
        "Open the sample document",
        "Run the mesh command",
    ]
    assert event["extra"]["error_details"] == "RuntimeError: mesh kernel failed"
    assert event["contexts"]["parashell_document"]["document_name"] == "sample.FCStd"
    assert event["contexts"]["parashell_document"]["object_count"] == 3


def test_suggest_endpoint_files_sentry_event(monkeypatch):
    captured = install_route_fakes(monkeypatch)
    response = TestClient(main.app).put(
        "/suggest",
        headers={"authorization": "Bearer token"},
        json=valid_feature_payload(),
    )
    assert response.status_code == 200
    assert response.json()["reporter_email"] == "reporter@example.com"
    event = captured["event"]
    assert event["logentry"]["formatted"] == "[Feature Request] Add pattern along path"
    assert event["level"] == "info"
    assert event["tags"]["parashell.report_kind"] == "feature_request"
    assert event["tags"]["parashell.area"] == "modeling"
    assert event["tags"]["parashell.impact"] == "major"
    assert event["extra"]["use_cases"] == ["Chain links", "Fence pickets"]


def test_report_endpoint_omits_event_url_without_organization(monkeypatch):
    install_route_fakes(
        monkeypatch, settings=make_route_settings(sentry_organization_url="")
    )
    response = TestClient(main.app).put(
        "/report",
        headers={"authorization": "Bearer token"},
        json=valid_report_payload(),
    )
    assert response.status_code == 200
    assert response.json()["event_url"] is None


@pytest.mark.parametrize("path", ["/report", "/suggest"])
def test_endpoints_reject_disallowed_user(monkeypatch, path):
    main.app.state.settings = make_route_settings(allowed_users=frozenset({"allowed"}))
    main.app.state.rate_limiter = None
    monkeypatch.setattr(
        main, "_verify_workos_token", lambda request, settings: {"sub": "blocked"}
    )

    def fail_if_called(*args, **kwargs):
        raise AssertionError("Sentry must not be called for a disallowed subject")

    monkeypatch.setattr(main, "create_sentry_event", fail_if_called)
    payload = valid_report_payload() if path == "/report" else valid_feature_payload()
    response = TestClient(main.app).put(
        path, headers={"authorization": "Bearer token"}, json=payload
    )
    assert response.status_code == 403
    assert response.json()["detail"].startswith("user is not permitted to ")


def test_report_endpoint_enforces_rate_limit(monkeypatch):
    install_route_fakes(monkeypatch)
    checked = []

    class Blocker:
        def check(self, user_id):
            checked.append(user_id)
            raise main.HTTPException(status_code=429, detail="rate limit exceeded")

    main.app.state.rate_limiter = Blocker()
    try:
        response = TestClient(main.app).put(
            "/report",
            headers={"authorization": "Bearer token"},
            json=valid_report_payload(),
        )
    finally:
        main.app.state.rate_limiter = None
    assert response.status_code == 429
    assert checked == ["user_123"]


def test_report_endpoint_maps_sentry_errors(monkeypatch):
    install_route_fakes(monkeypatch)

    def fail_event(target, event):
        raise core.ReportError(502, "failed to reach Sentry")

    monkeypatch.setattr(main, "create_sentry_event", fail_event)
    response = TestClient(main.app).put(
        "/report",
        headers={"authorization": "Bearer token"},
        json=valid_report_payload(),
    )
    assert response.status_code == 502
    assert response.json()["detail"] == "failed to reach Sentry"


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
def test_report_endpoint_rejects_bad_payloads_before_sentry(
    monkeypatch, payload_update, expected_detail
):
    captured = install_route_fakes(monkeypatch)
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


@pytest.mark.parametrize(
    ("payload_update", "expected_detail"),
    [
        ({"area": "unknown"}, "Input should be"),
        ({"impact": "huge"}, "Input should be"),
        ({"use_cases": [""]}, "use_cases entries cannot be empty"),
        (
            {"use_cases": ["x" * 501]},
            "each use case must be 500 characters or fewer",
        ),
    ],
)
def test_suggest_endpoint_rejects_bad_payloads_before_sentry(
    monkeypatch, payload_update, expected_detail
):
    captured = install_route_fakes(monkeypatch)
    payload = valid_feature_payload()
    payload.update(payload_update)
    response = TestClient(main.app).put(
        "/suggest",
        headers={"authorization": "Bearer token"},
        json=payload,
    )
    assert response.status_code == 422
    assert expected_detail in response.text
    assert captured == {}


def test_report_endpoint_auth_failure_stops_before_email_and_sentry(monkeypatch):
    main.app.state.settings = make_route_settings()
    main.app.state.rate_limiter = None

    def reject_token(request, settings):
        raise main._auth_error("invalid bearer token")

    def fail_if_called(*args, **kwargs):
        raise AssertionError("downstream integrations must not run after auth failure")

    monkeypatch.setattr(main, "_verify_workos_token", reject_token)
    monkeypatch.setattr(main, "resolve_reporter_email", fail_if_called)
    monkeypatch.setattr(main, "create_sentry_event", fail_if_called)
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
    captured = install_route_fakes(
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
    assert captured["event"]["user"]["email"] == "fallback@example.com"
    assert captured["event"]["user"]["id"] == "user_without_email"


def test_report_endpoint_keeps_reserved_tags_over_configured_tags(monkeypatch):
    captured = install_route_fakes(
        monkeypatch,
        settings=make_route_settings(
            extra_tags={"parashell.severity": "ignored", "ops": "oncall"}
        ),
    )
    response = TestClient(main.app).put(
        "/report",
        headers={"authorization": "Bearer token"},
        json=valid_report_payload(),
    )
    assert response.status_code == 200
    assert captured["event"]["tags"]["parashell.severity"] == "critical"
    assert captured["event"]["tags"]["ops"] == "oncall"


def install_real_auth_route_state(monkeypatch, *, claims, settings=None):
    main.app.state.settings = settings or make_route_settings()
    main.app.state.rate_limiter = None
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
    monkeypatch.setattr(main, "create_sentry_event", fail_if_called)
    response = TestClient(main.app).put("/report", json=valid_report_payload())
    assert response.status_code == 401
    assert response.json()["detail"] == "missing bearer token"


def test_report_endpoint_real_auth_rejects_unexpected_issuer_before_sentry(monkeypatch):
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
            "Sentry must not be called for a token from the wrong issuer"
        )

    monkeypatch.setattr(main, "create_sentry_event", fail_if_called)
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
            "email and Sentry integrations must not run for a disallowed subject"
        )

    monkeypatch.setattr(main, "resolve_reporter_email", fail_if_called)
    monkeypatch.setattr(main, "create_sentry_event", fail_if_called)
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
            allowed_users=frozenset({"user_123"}), extra_tags={"ops": "oncall"}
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

    def fake_create_sentry_event(target, event):
        captured.update({"target": target, "event": event})
        return core.ReportResult(
            event_id="feedfacefeedfacefeedfacefeedface",
            event_url=None,
            reporter_email=None,
        )

    monkeypatch.setattr(main, "create_sentry_event", fake_create_sentry_event)
    response = TestClient(main.app).put(
        "/report",
        headers={"authorization": "Bearer signed.jwt"},
        json=valid_report_payload(category="performance", severity="low"),
    )
    assert response.status_code == 200
    assert response.json()["reporter_email"] == "looked-up@example.com"
    assert captured["event"]["tags"]["parashell.category"] == "performance"
    assert captured["event"]["tags"]["parashell.severity"] == "low"
    assert captured["event"]["tags"]["ops"] == "oncall"
    assert captured["event"]["level"] == "info"
    assert captured["event"]["user"]["email"] == "looked-up@example.com"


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

    monkeypatch.setenv("SENTRY_DSN", TEST_DSN)
    monkeypatch.setenv("RECEPTION_EVENT_TAGS", "team=platform")
    monkeypatch.delenv("UPSTASH_REDIS_REST_URL", raising=False)
    monkeypatch.setattr(main, "_workos_client_id", lambda: "client_from_hostcontrol")
    monkeypatch.setattr(main.jwt, "PyJWKClient", FakeJwksClient)

    async def exercise_lifespan():
        async with main.lifespan(main.app):
            settings = main.app.state.settings
            assert settings.sentry_target.envelope_url == TEST_ENVELOPE_URL
            assert settings.extra_tags == {"team": "platform"}
            assert settings.workos_client_id == "client_from_hostcontrol"
            assert main.app.state.rate_limiter is None
            assert created_jwks_urls == [
                "https://api.workos.com/sso/jwks/client_from_hostcontrol"
            ]
            assert isinstance(main.app.state.jwks_client, FakeJwksClient)

    import asyncio

    asyncio.run(exercise_lifespan())


def test_lifespan_builds_rate_limiter_when_upstash_configured(monkeypatch):
    monkeypatch.setenv("SENTRY_DSN", TEST_DSN)
    monkeypatch.setenv("UPSTASH_REDIS_REST_URL", "https://upstash.test")
    monkeypatch.setattr(main, "_workos_client_id", lambda: "client_123")
    monkeypatch.setattr(main.jwt, "PyJWKClient", lambda url: SimpleNamespace(url=url))
    built = {}

    def fake_build_rate_limiter(service, max_requests, window_seconds):
        built.update(
            {
                "service": service,
                "max_requests": max_requests,
                "window_seconds": window_seconds,
            }
        )
        return SimpleNamespace(check=lambda user_id: None)

    monkeypatch.setattr(main, "build_rate_limiter", fake_build_rate_limiter)

    async def exercise_lifespan():
        async with main.lifespan(main.app):
            assert main.app.state.rate_limiter is not None

    import asyncio

    asyncio.run(exercise_lifespan())
    assert built == {
        "service": "reception",
        "max_requests": 10,
        "window_seconds": 60,
    }


def test_report_endpoint_real_auth_maps_jwt_decode_failure_to_401(monkeypatch):
    main.app.state.settings = make_route_settings()
    main.app.state.rate_limiter = None
    main.app.state.jwks_client = SimpleNamespace(
        get_signing_key_from_jwt=lambda token: SimpleNamespace(key="public-key")
    )

    def reject_decode(*args, **kwargs):
        raise main.jwt.InvalidTokenError("bad token")

    def fail_if_called(*args, **kwargs):
        raise AssertionError("downstream integrations must not run for invalid JWTs")

    monkeypatch.setattr(main.jwt, "decode", reject_decode)
    monkeypatch.setattr(main, "resolve_reporter_email", fail_if_called)
    monkeypatch.setattr(main, "create_sentry_event", fail_if_called)
    response = TestClient(main.app).put(
        "/report",
        headers={"authorization": "Bearer invalid.jwt"},
        json=valid_report_payload(),
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "invalid bearer token"
