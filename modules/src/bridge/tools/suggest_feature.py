import json
import os
import urllib.error
import urllib.request
from typing import Literal

import discovery
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import logger, mcp, text_response

_AREAS = (
    "modeling",
    "sketching",
    "spreadsheets",
    "assemblies",
    "drawings",
    "import_export",
    "rendering",
    "measurement",
    "agent_tools",
    "ui",
    "performance",
    "integrations",
    "other",
)

_IMPACTS = ("minor", "moderate", "major", "transformative")


def _reception_suggest_url() -> str:
    override = os.environ.get("PARASHELL_RECEPTION_SUGGEST_URL", "").strip()
    if override:
        return override
    return discovery.discover_reception_suggest_url()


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
def suggest_feature(
    ctx: Context,
    title: str,
    area: Literal[
        "modeling",
        "sketching",
        "spreadsheets",
        "assemblies",
        "drawings",
        "import_export",
        "rendering",
        "measurement",
        "agent_tools",
        "ui",
        "performance",
        "integrations",
        "other",
    ],
    impact: Literal["minor", "moderate", "major", "transformative"],
    summary: str,
    problem: str,
    proposed_solution: str = "",
    use_cases: list[str] | None = None,
    alternatives: str = "",
    parashell_version: str = "",
    agent_assessment: str = "",
) -> list[TextContent]:
    """THIS IS THE FEATURE SUGGESTER, USE THIS TO PROPOSE NEW PARASHELL CAPABILITIES OR IMPROVEMENTS"""
    for field_value, field_name, minimum, maximum in (
        (title, "title", 5, 120),
        (summary, "summary", 20, 2000),
        (problem, "problem", 10, 2000),
    ):
        error = _length_error(field_value, field_name, minimum, maximum)
        if error:
            return text_response(error)

    if area not in _AREAS:
        return text_response("Unknown area: " + str(area))
    if impact not in _IMPACTS:
        return text_response("Unknown impact: " + str(impact))

    payload: dict = {
        "title": title.strip(),
        "area": area,
        "impact": impact,
        "summary": summary.strip(),
        "problem": problem.strip(),
    }

    if proposed_solution.strip():
        error = _length_error(proposed_solution, "proposed_solution", 3, 2000)
        if error:
            return text_response(error)
        payload["proposed_solution"] = proposed_solution.strip()

    if use_cases:
        if len(use_cases) > 30:
            return text_response("Provide at most 30 use cases.")
        cleaned_use_cases = []
        for use_case in use_cases:
            text = (use_case or "").strip()
            if not text:
                return text_response("Use cases cannot be empty.")
            if len(text) > 500:
                return text_response("Each use case must be 500 characters or fewer.")
            cleaned_use_cases.append(text)
        payload["use_cases"] = cleaned_use_cases

    if alternatives.strip():
        error = _length_error(alternatives, "alternatives", 3, 2000)
        if error:
            return text_response(error)
        payload["alternatives"] = alternatives.strip()

    if parashell_version.strip():
        payload["parashell_version"] = parashell_version.strip()[:60]

    if agent_assessment.strip():
        error = _length_error(agent_assessment, "agent_assessment", 10, 2000)
        if error:
            return text_response(error)
        payload["agent_assessment"] = agent_assessment.strip()

    token = _workos_access_token()
    if not token:
        return text_response(
            "Cannot suggest the feature: no signed-in Parashell user was found. Ask "
            "the user to sign in, then try again."
        )

    try:
        suggest_url = _reception_suggest_url()
    except Exception as e:
        logger.error(f"Reception endpoint resolution failed: {e}")
        return text_response("Could not reach the feature suggestion service.")

    request = urllib.request.Request(
        suggest_url,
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
        return text_response(f"Failed to suggest the feature (HTTP {e.code}){suffix}")
    except Exception as e:
        logger.error(f"Reception request failed: {e}")
        return text_response(
            "Failed to suggest the feature: the suggestion service is unreachable."
        )

    number = result.get("issue_number")
    url = result.get("issue_url")
    if not url:
        return text_response(
            "The feature request was submitted but no confirmation URL was returned."
        )
    return text_response(f"Feature request submitted as #{number}: {url}")
