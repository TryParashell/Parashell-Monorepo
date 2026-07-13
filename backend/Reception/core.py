from __future__ import annotations

import json
from datetime import datetime, timezone
from enum import Enum
from urllib.error import HTTPError, URLError
from urllib.request import Request as UrlRequest, urlopen

from pydantic import BaseModel, ConfigDict, Field

_GITHUB_API_BASE = "https://api.github.com"
_WORKOS_API_BASE = "https://api.workos.com"
_HTTP_TIMEOUT = 15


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
    issue_number: int
    issue_url: str
    reporter_email: str | None


def _severity_labels(severity: IssueSeverity) -> str:
    return "severity:" + severity.value


def _category_labels(category: IssueCategory) -> str:
    return "category:" + category.value


def issue_labels(report: ReportRequest, extra_labels: list[str]) -> list[str]:
    labels = [
        "agent-report",
        _category_labels(report.category),
        _severity_labels(report.severity),
    ]
    for label in extra_labels:
        cleaned = label.strip()
        if cleaned and cleaned not in labels:
            labels.append(cleaned)
    return labels


def _quote_block(text: str) -> str:
    fence = "```"
    if fence in text:
        fence = "~~~"
    return fence + "\n" + text.strip() + "\n" + fence


def render_issue(
    report: ReportRequest, reporter_email: str | None, user_id: str
) -> tuple[str, str]:
    steps = report.normalized_steps()
    reported_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    title = f"[Agent Report] {report.title}"

    lines: list[str] = []
    lines.append("> Filed automatically by the Parashell agent via Reception.")
    lines.append("")
    lines.append("## Reporter")
    lines.append("")
    lines.append(f"- **Email:** {reporter_email or 'unavailable'}")
    lines.append(f"- **WorkOS user id:** `{user_id}`")
    lines.append(f"- **Reported at:** {reported_at}")
    if report.parashell_version:
        lines.append(f"- **Parashell build:** {report.parashell_version}")
    lines.append("")
    lines.append("## Classification")
    lines.append("")
    lines.append(f"- **Category:** {report.category.value}")
    lines.append(f"- **Severity:** {report.severity.value}")
    if report.tool_name:
        lines.append(f"- **Tool / operation:** `{report.tool_name}`")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append(report.summary)
    lines.append("")
    lines.append("## Actual behavior")
    lines.append("")
    lines.append(report.actual_behavior)
    lines.append("")
    if report.expected_behavior:
        lines.append("## Expected behavior")
        lines.append("")
        lines.append(report.expected_behavior)
        lines.append("")
    if steps:
        lines.append("## Reproduction steps")
        lines.append("")
        for index, step in enumerate(steps, start=1):
            lines.append(f"{index}. {step}")
        lines.append("")
    if report.document_context is not None:
        context = report.document_context
        context_rows = []
        if context.document_name:
            context_rows.append(f"- **Document:** {context.document_name}")
        if context.active_object:
            context_rows.append(f"- **Active object:** {context.active_object}")
        if context.object_count is not None:
            context_rows.append(f"- **Object count:** {context.object_count}")
        if context.units:
            context_rows.append(f"- **Units:** {context.units}")
        if context_rows:
            lines.append("## Document context")
            lines.append("")
            lines.extend(context_rows)
            lines.append("")
    if report.error_details:
        lines.append("## Error details")
        lines.append("")
        lines.append(_quote_block(report.error_details))
        lines.append("")
    if report.agent_assessment:
        lines.append("## Agent assessment")
        lines.append("")
        lines.append(report.agent_assessment)
        lines.append("")

    return title, "\n".join(lines).strip() + "\n"


def feature_labels(request: FeatureRequest, extra_labels: list[str]) -> list[str]:
    labels = [
        "agent-report",
        "feature-request",
        "area:" + request.area.value,
        "impact:" + request.impact.value,
    ]
    for label in extra_labels:
        cleaned = label.strip()
        if cleaned and cleaned not in labels:
            labels.append(cleaned)
    return labels


def render_feature(
    request: FeatureRequest, reporter_email: str | None, user_id: str
) -> tuple[str, str]:
    use_cases = request.normalized_use_cases()
    reported_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    title = f"[Feature Request] {request.title}"

    lines: list[str] = []
    lines.append("> Filed automatically by the Parashell agent via Reception.")
    lines.append("")
    lines.append("## Requester")
    lines.append("")
    lines.append(f"- **Email:** {reporter_email or 'unavailable'}")
    lines.append(f"- **WorkOS user id:** `{user_id}`")
    lines.append(f"- **Requested at:** {reported_at}")
    if request.parashell_version:
        lines.append(f"- **Parashell build:** {request.parashell_version}")
    lines.append("")
    lines.append("## Classification")
    lines.append("")
    lines.append(f"- **Area:** {request.area.value}")
    lines.append(f"- **Expected impact:** {request.impact.value}")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append(request.summary)
    lines.append("")
    lines.append("## Problem this solves")
    lines.append("")
    lines.append(request.problem)
    lines.append("")
    if request.proposed_solution:
        lines.append("## Proposed solution")
        lines.append("")
        lines.append(request.proposed_solution)
        lines.append("")
    if use_cases:
        lines.append("## Use cases")
        lines.append("")
        for use_case in use_cases:
            lines.append(f"- {use_case}")
        lines.append("")
    if request.alternatives:
        lines.append("## Alternatives considered")
        lines.append("")
        lines.append(request.alternatives)
        lines.append("")
    if request.agent_assessment:
        lines.append("## Agent assessment")
        lines.append("")
        lines.append(request.agent_assessment)
        lines.append("")

    return title, "\n".join(lines).strip() + "\n"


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
            "User-Agent": "PS-Reception/0.1.0",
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


def create_github_issue(
    repo: str, github_token: str, title: str, body: str, labels: list[str]
) -> ReportResult:
    payload = json.dumps({"title": title, "body": body, "labels": labels}).encode(
        "utf-8"
    )
    request = UrlRequest(
        f"{_GITHUB_API_BASE}/repos/{repo}/issues",
        data=payload,
        headers={
            "Authorization": "Bearer " + github_token,
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "PS-Reception/0.1.0",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=_HTTP_TIMEOUT) as response:
            document = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = "GitHub rejected the issue"
        if exc.code in (401, 403):
            detail = "Reception is not authorized to file GitHub issues"
        elif exc.code == 404:
            detail = "the configured GitHub repository was not found"
        raise ReportError(502, detail) from exc
    except (URLError, OSError, ValueError) as exc:
        raise ReportError(502, "failed to reach GitHub") from exc

    if not isinstance(document, dict):
        raise ReportError(502, "GitHub returned an unexpected response")
    number = document.get("number")
    url = document.get("html_url")
    if not isinstance(number, int) or not isinstance(url, str):
        raise ReportError(502, "GitHub returned an unexpected response")
    return ReportResult(issue_number=number, issue_url=url, reporter_email=None)
