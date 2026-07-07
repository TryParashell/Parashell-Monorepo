import json
import os
import urllib.error
import urllib.request
from typing import Literal

import discovery
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import logger, mcp, text_response

_CATEGORIES = (
    "crash",
    "incorrect_geometry",
    "tool_failure",
    "data_loss",
    "performance",
    "ui_glitch",
    "auth",
    "export",
    "degraded_experience",
    "other",
)

_SEVERITIES = ("low", "medium", "high", "critical")


def _reception_url() -> str:
    override = os.environ.get("PARASHELL_RECEPTION_URL", "").strip()
    if override:
        return override
    return discovery.discover_reception_url()


def _workos_access_token() -> str | None:
    try:
        import auth_core

        return auth_core.valid_access_token()
    except Exception:
        return None


def _length_error(
    value: str, field_name: str, minimum: int, maximum: int
) -> str | None:
    text = (value or "").strip()
    if len(text) < minimum:
        return f"'{field_name}' must be at least {minimum} characters."
    if len(text) > maximum:
        return f"'{field_name}' must be at most {maximum} characters."
    return None


@mcp.tool()
def report_issue(
    ctx: Context,
    title: str,
    category: Literal[
        "crash",
        "incorrect_geometry",
        "tool_failure",
        "data_loss",
        "performance",
        "ui_glitch",
        "auth",
        "export",
        "degraded_experience",
        "other",
    ],
    severity: Literal["low", "medium", "high", "critical"],
    summary: str,
    actual_behavior: str,
    expected_behavior: str = "",
    reproduction_steps: list[str] | None = None,
    tool_name: str = "",
    parashell_version: str = "",
    document_name: str = "",
    active_object: str = "",
    object_count: int | None = None,
    units: str = "",
    error_details: str = "",
    agent_assessment: str = "",
) -> list[TextContent]:
    """Report a Parashell software problem so it can be filed as a GitHub issue.

    Use this ONLY for problems caused by Parashell itself — a tool that failed
    or errored, geometry the software produced incorrectly, a crash, data loss,
    an export that came out wrong, an auth failure, or behavior that clearly
    degraded the user's experience. Do NOT use it for your own mistakes that you
    can simply fix, for user questions, or for normal design iteration. Report
    genuinely breaking or degrading issues, not minor annoyances.

    The report is sent under the signed-in user's identity; their email is added
    to the issue automatically by the server. Do not put personal data in the
    fields.

    Args:
        title: Short problem statement (5-120 characters).
        category: The kind of problem.
        severity: How badly it affects the user: low, medium, high, or critical.
        summary: What happened and why it matters (20-2000 characters).
        actual_behavior: What the software actually did (10-2000 characters).
        expected_behavior: What should have happened instead (optional).
        reproduction_steps: Ordered steps that trigger the problem (optional, up
            to 30 steps, 500 characters each).
        tool_name: The Parashell tool or operation involved (optional).
        parashell_version: The Parashell build string, e.g. v0.1.1dev (optional).
        document_name: Active document name for context (optional).
        active_object: Object involved in the problem (optional).
        object_count: Number of objects in the document (optional).
        units: Document units for context (optional).
        error_details: Raw error message or traceback text (optional).
        agent_assessment: Your own read on the root cause or impact (optional,
            10-2000 characters when provided).
    """
    for field_value, field_name, minimum, maximum in (
        (title, "title", 5, 120),
        (summary, "summary", 20, 2000),
        (actual_behavior, "actual_behavior", 10, 2000),
    ):
        error = _length_error(field_value, field_name, minimum, maximum)
        if error:
            return text_response(error)

    if category not in _CATEGORIES:
        return text_response("Unknown category: " + str(category))
    if severity not in _SEVERITIES:
        return text_response("Unknown severity: " + str(severity))

    payload: dict = {
        "title": title.strip(),
        "category": category,
        "severity": severity,
        "summary": summary.strip(),
        "actual_behavior": actual_behavior.strip(),
    }

    if expected_behavior.strip():
        error = _length_error(expected_behavior, "expected_behavior", 3, 2000)
        if error:
            return text_response(error)
        payload["expected_behavior"] = expected_behavior.strip()

    if reproduction_steps:
        if len(reproduction_steps) > 30:
            return text_response("Provide at most 30 reproduction steps.")
        cleaned_steps = []
        for step in reproduction_steps:
            text = (step or "").strip()
            if not text:
                return text_response("Reproduction steps cannot be empty.")
            if len(text) > 500:
                return text_response(
                    "Each reproduction step must be 500 characters or fewer."
                )
            cleaned_steps.append(text)
        payload["reproduction_steps"] = cleaned_steps

    if tool_name.strip():
        payload["tool_name"] = tool_name.strip()[:120]
    if parashell_version.strip():
        payload["parashell_version"] = parashell_version.strip()[:60]

    context_payload: dict = {}
    if document_name.strip():
        context_payload["document_name"] = document_name.strip()[:200]
    if active_object.strip():
        context_payload["active_object"] = active_object.strip()[:200]
    if object_count is not None:
        if object_count < 0:
            return text_response("object_count cannot be negative.")
        context_payload["object_count"] = int(object_count)
    if units.strip():
        context_payload["units"] = units.strip()[:40]
    if context_payload:
        payload["document_context"] = context_payload

    if error_details.strip():
        payload["error_details"] = error_details.strip()[:8000]

    if agent_assessment.strip():
        error = _length_error(agent_assessment, "agent_assessment", 10, 2000)
        if error:
            return text_response(error)
        payload["agent_assessment"] = agent_assessment.strip()

    token = _workos_access_token()
    if not token:
        return text_response(
            "Cannot report the issue: no signed-in Parashell user was found. Ask the "
            "user to sign in, then try again."
        )

    try:
        report_url = _reception_url()
    except Exception as e:
        logger.error(f"Reception endpoint resolution failed: {e}")
        return text_response("Could not reach the issue reporting service.")

    request = urllib.request.Request(
        report_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Bearer " + token,
            "User-Agent": discovery.BRIDGE_USER_AGENT,
        },
        method="PUT",
    )
    try:
        with urllib.request.urlopen(
            request, timeout=20, context=discovery.verifying_ssl_context()
        ) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            body = json.loads(e.read().decode("utf-8"))
            detail = body.get("detail") if isinstance(body, dict) else ""
        except Exception:
            detail = ""
        logger.error(f"Reception returned HTTP {e.code}: {e.reason}")
        suffix = f": {detail}" if detail else ""
        return text_response(f"Failed to report the issue (HTTP {e.code}){suffix}")
    except Exception as e:
        logger.error(f"Reception request failed: {e}")
        return text_response(
            "Failed to report the issue: the reporting service is unreachable."
        )

    number = result.get("issue_number")
    url = result.get("issue_url")
    if not url:
        return text_response(
            "The issue was submitted but no confirmation URL was returned."
        )
    return text_response(f"Issue reported successfully as #{number}: {url}")
