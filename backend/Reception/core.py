from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from enum import Enum
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request as UrlRequest, urlopen

from pydantic import BaseModel, ConfigDict, Field

_WORKOS_API_BASE = "https://api.workos.com"
_HTTP_TIMEOUT = 15
_USER_AGENT = "PS-Reception/0.1.0"
_SENTRY_VERSION = 7
_SENTRY_PLATFORM = "other"
_SENTRY_LOGGER = "parashell.reception"
_SENTRY_SDK_NAME = "parashell.reception"
_SENTRY_SDK_VERSION = "0.1.0"
_TAG_VALUE_LIMIT = 200


class ReportError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class IssueCategory(str, Enum):
    crash = "crash"
    incorrect_geometry = "incorrect_geometry"
    tool_failure = "tool_failure"
    data_loss = "data_loss"
    performance = "performance"
    ui_glitch = "ui_glitch"
    auth = "auth"
    export = "export"
    degraded_experience = "degraded_experience"
    other = "other"


class IssueSeverity(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class FeatureArea(str, Enum):
    modeling = "modeling"
    sketching = "sketching"
    spreadsheets = "spreadsheets"
    assemblies = "assemblies"
    drawings = "drawings"
    import_export = "import_export"
    rendering = "rendering"
    measurement = "measurement"
    agent_tools = "agent_tools"
    ui = "ui"
    performance = "performance"
    integrations = "integrations"
    other = "other"


class FeatureImpact(str, Enum):
    minor = "minor"
    moderate = "moderate"
    major = "major"
    transformative = "transformative"


_SEVERITY_LEVELS = {
    IssueSeverity.low: "info",
    IssueSeverity.medium: "warning",
    IssueSeverity.high: "error",
    IssueSeverity.critical: "fatal",
}


class DocumentContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_name: str | None = Field(default=None, max_length=200)
    active_object: str | None = Field(default=None, max_length=200)
    object_count: int | None = Field(default=None, ge=0, le=1_000_000)
    units: str | None = Field(default=None, max_length=40)


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=5, max_length=120)
    category: IssueCategory
    severity: IssueSeverity
    summary: str = Field(min_length=20, max_length=2000)
    actual_behavior: str = Field(min_length=10, max_length=2000)
    expected_behavior: str | None = Field(default=None, min_length=3, max_length=2000)
    reproduction_steps: list[str] | None = Field(default=None, max_length=30)
    tool_name: str | None = Field(default=None, max_length=120)
    parashell_version: str | None = Field(default=None, max_length=60)
    document_context: DocumentContext | None = None
    error_details: str | None = Field(default=None, max_length=8000)
    agent_assessment: str | None = Field(default=None, min_length=10, max_length=2000)

    def normalized_steps(self) -> list[str]:
        if not self.reproduction_steps:
            return []
        cleaned: list[str] = []
        for step in self.reproduction_steps:
            text = step.strip()
            if not text:
                raise ReportError(422, "reproduction_steps entries cannot be empty")
            if len(text) > 500:
                raise ReportError(
                    422, "each reproduction step must be 500 characters or fewer"
                )
            cleaned.append(text)
        return cleaned


class FeatureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=5, max_length=120)
    area: FeatureArea
    impact: FeatureImpact
    summary: str = Field(min_length=20, max_length=2000)
    problem: str = Field(min_length=10, max_length=2000)
    proposed_solution: str | None = Field(default=None, min_length=3, max_length=2000)
    use_cases: list[str] | None = Field(default=None, max_length=30)
    alternatives: str | None = Field(default=None, min_length=3, max_length=2000)
    parashell_version: str | None = Field(default=None, max_length=60)
    agent_assessment: str | None = Field(default=None, min_length=10, max_length=2000)

    def normalized_use_cases(self) -> list[str]:
        if not self.use_cases:
            return []
        cleaned: list[str] = []
        for use_case in self.use_cases:
            text = use_case.strip()
            if not text:
                raise ReportError(422, "use_cases entries cannot be empty")
            if len(text) > 500:
                raise ReportError(422, "each use case must be 500 characters or fewer")
            cleaned.append(text)
        return cleaned


class ReportResult(BaseModel):
    event_id: str
    event_url: str | None
    reporter_email: str | None


class SentryTarget(BaseModel):
    model_config = ConfigDict(frozen=True)

    dsn: str
    envelope_url: str
    public_key: str
    project_id: str


def parse_sentry_dsn(dsn: str) -> SentryTarget:
    cleaned = dsn.strip()
    parsed = urlsplit(cleaned)
    if parsed.scheme not in ("http", "https"):
        raise RuntimeError("SENTRY_DSN must use http or https")
    if not parsed.hostname or not parsed.username:
        raise RuntimeError("SENTRY_DSN is missing a public key or host")
    segments = [segment for segment in parsed.path.split("/") if segment]
    if not segments:
        raise RuntimeError("SENTRY_DSN is missing a project id")
    project_id = segments[-1]
    host = parsed.hostname
    if parsed.port:
        host = f"{host}:{parsed.port}"
    base = f"{parsed.scheme}://{host}"
    prefix = "/".join(segments[:-1])
    if prefix:
        base = f"{base}/{prefix}"
    return SentryTarget(
        dsn=cleaned,
        envelope_url=f"{base}/api/{project_id}/envelope/",
        public_key=parsed.username,
        project_id=project_id,
    )


def event_search_url(organization_url: str | None, event_id: str) -> str | None:
    if not organization_url:
        return None
    return organization_url.rstrip("/") + "/issues/?query=" + event_id


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _timestamp(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")


def _tag_value(value: object) -> str:
    return str(value)[:_TAG_VALUE_LIMIT]


def _merge_tags(tags: dict[str, str], extra_tags: dict[str, str]) -> dict[str, str]:
    merged = dict(tags)
    for key, value in extra_tags.items():
        cleaned_key = key.strip()
        if cleaned_key and cleaned_key not in merged:
            merged[cleaned_key] = _tag_value(value.strip())
    return merged


def _document_context(context: DocumentContext | None) -> dict | None:
    if context is None:
        return None
    values = {
        key: value
        for key, value in context.model_dump().items()
        if value is not None and value != ""
    }
    if not values:
        return None
    values["type"] = "parashell_document"
    return values


def _base_event(
    title: str,
    level: str,
    transaction: str,
    reporter_email: str | None,
    user_id: str,
    environment: str,
    release: str | None,
) -> dict:
    event: dict = {
        "event_id": uuid.uuid4().hex,
        "timestamp": _timestamp(_now()),
        "platform": _SENTRY_PLATFORM,
        "level": level,
        "logger": _SENTRY_LOGGER,
        "transaction": transaction,
        "environment": environment,
        "logentry": {"formatted": title},
        "sdk": {"name": _SENTRY_SDK_NAME, "version": _SENTRY_SDK_VERSION},
        "user": {"id": user_id},
    }
    if release:
        event["release"] = release
    if reporter_email:
        event["user"]["email"] = reporter_email
    return event


def issue_level(severity: IssueSeverity) -> str:
    return _SEVERITY_LEVELS[severity]


def build_issue_event(
    report: ReportRequest,
    reporter_email: str | None,
    user_id: str,
    extra_tags: dict[str, str],
    environment: str,
    release: str | None,
) -> dict:
    steps = report.normalized_steps()
    title = f"[Agent Report] {report.title}"
    event = _base_event(
        title,
        issue_level(report.severity),
        "PUT /report",
        reporter_email,
        user_id,
        environment,
        release,
    )
    event["fingerprint"] = [
        "parashell-agent-report",
        report.category.value,
        report.title.casefold(),
    ]
    tags = {
        "parashell.surface": "reception",
        "parashell.report_kind": "agent_report",
        "parashell.category": report.category.value,
        "parashell.severity": report.severity.value,
    }
    if report.tool_name:
        tags["parashell.tool"] = _tag_value(report.tool_name)
    if report.parashell_version:
        tags["parashell.version"] = _tag_value(report.parashell_version)
    event["tags"] = _merge_tags(tags, extra_tags)

    extra: dict = {
        "title": report.title,
        "summary": report.summary,
        "actual_behavior": report.actual_behavior,
        "workos_user_id": user_id,
        "reporter_email": reporter_email or "unavailable",
    }
    if report.expected_behavior:
        extra["expected_behavior"] = report.expected_behavior
    if steps:
        extra["reproduction_steps"] = steps
    if report.error_details:
        extra["error_details"] = report.error_details
    if report.agent_assessment:
        extra["agent_assessment"] = report.agent_assessment
    event["extra"] = extra

    document_context = _document_context(report.document_context)
    if document_context is not None:
        event["contexts"] = {"parashell_document": document_context}
    return event


def build_feature_event(
    request: FeatureRequest,
    reporter_email: str | None,
    user_id: str,
    extra_tags: dict[str, str],
    environment: str,
    release: str | None,
) -> dict:
    use_cases = request.normalized_use_cases()
    title = f"[Feature Request] {request.title}"
    event = _base_event(
        title,
        "info",
        "PUT /suggest",
        reporter_email,
        user_id,
        environment,
        release,
    )
    event["fingerprint"] = [
        "parashell-feature-request",
        request.area.value,
        request.title.casefold(),
    ]
    tags = {
        "parashell.surface": "reception",
        "parashell.report_kind": "feature_request",
        "parashell.area": request.area.value,
        "parashell.impact": request.impact.value,
    }
    if request.parashell_version:
        tags["parashell.version"] = _tag_value(request.parashell_version)
    event["tags"] = _merge_tags(tags, extra_tags)

    extra: dict = {
        "title": request.title,
        "summary": request.summary,
        "problem": request.problem,
        "workos_user_id": user_id,
        "reporter_email": reporter_email or "unavailable",
    }
    if request.proposed_solution:
        extra["proposed_solution"] = request.proposed_solution
    if use_cases:
        extra["use_cases"] = use_cases
    if request.alternatives:
        extra["alternatives"] = request.alternatives
    if request.agent_assessment:
        extra["agent_assessment"] = request.agent_assessment
    event["extra"] = extra
    return event


def resolve_reporter_email(
    claims: dict, user_id: str, workos_api_key: str | None
) -> str | None:
    email = claims.get("email")
    if isinstance(email, str) and "@" in email:
        return email.strip()

    if not workos_api_key:
        return None

    request = UrlRequest(
        f"{_WORKOS_API_BASE}/user_management/users/{user_id}",
        headers={
            "Authorization": "Bearer " + workos_api_key,
            "Accept": "application/json",
            "User-Agent": _USER_AGENT,
        },
        method="GET",
    )
    try:
        with urlopen(request, timeout=_HTTP_TIMEOUT) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, OSError, ValueError):
        return None
    candidate = payload.get("email") if isinstance(payload, dict) else None
    if isinstance(candidate, str) and "@" in candidate:
        return candidate.strip()
    return None


def _sentry_auth_header(public_key: str) -> str:
    return (
        f"Sentry sentry_version={_SENTRY_VERSION}, "
        f"sentry_client={_USER_AGENT}, "
        f"sentry_key={public_key}"
    )


def build_envelope(target: SentryTarget, event: dict) -> bytes:
    payload = json.dumps(event, separators=(",", ":")).encode("utf-8")
    envelope_header = json.dumps(
        {
            "event_id": event["event_id"],
            "dsn": target.dsn,
            "sent_at": _timestamp(_now()),
        },
        separators=(",", ":"),
    ).encode("utf-8")
    item_header = json.dumps(
        {
            "type": "event",
            "length": len(payload),
            "content_type": "application/json",
        },
        separators=(",", ":"),
    ).encode("utf-8")
    return b"\n".join([envelope_header, item_header, payload]) + b"\n"


def create_sentry_event(target: SentryTarget, event: dict) -> ReportResult:
    request = UrlRequest(
        target.envelope_url,
        data=build_envelope(target, event),
        headers={
            "Content-Type": "application/x-sentry-envelope",
            "Accept": "application/json",
            "X-Sentry-Auth": _sentry_auth_header(target.public_key),
            "User-Agent": _USER_AGENT,
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=_HTTP_TIMEOUT) as response:
            body = response.read().decode("utf-8")
    except HTTPError as exc:
        detail = "Sentry rejected the event"
        if exc.code in (401, 403):
            detail = "Reception is not authorized to file Sentry events"
        elif exc.code == 404:
            detail = "the configured Sentry project was not found"
        elif exc.code == 413:
            detail = "the report was too large for Sentry"
        elif exc.code == 429:
            detail = "Sentry is rate limiting reports"
        raise ReportError(502, detail) from exc
    except (URLError, OSError) as exc:
        raise ReportError(502, "failed to reach Sentry") from exc

    event_id = event["event_id"]
    try:
        document = json.loads(body)
    except ValueError:
        document = None
    if isinstance(document, dict):
        accepted = document.get("id")
        if isinstance(accepted, str) and accepted.strip():
            event_id = accepted.strip()
    return ReportResult(event_id=event_id, event_url=None, reporter_email=None)
