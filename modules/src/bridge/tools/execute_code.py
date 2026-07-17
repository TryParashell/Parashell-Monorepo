import base64
import discovery
import json
import urllib.error
import urllib.request
from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from bridge import (
    FROZEN_CONTROL_DENIAL,
    FROZEN_CONTROL_UNAVAILABLE,
    _describe_cortex_flags,
    _get_cortex_url,
    _run_approved_code,
    _validate_word_count,
    frozen_control_violation,
    get_parashell_connection,
    logger,
    mcp,
    text_response,
)


def _workos_access_token() -> str | None:
    try:
        import auth_core

        return auth_core.valid_access_token()
    except Exception:
        return None


@mcp.tool()
def execute_code(
    ctx: Context, code: str, reason: str, expected_action: str, transaction_id: str
) -> list[TextContent | ImageContent]:
    """run approved python code"""
    reason_error = _validate_word_count(reason, "reason", 10, 25)
    if reason_error:
        return text_response(reason_error)
    expected_error = _validate_word_count(expected_action, "expected_action", 5, 15)
    if expected_error:
        return text_response(expected_error)

    try:
        is_frozen_violation = frozen_control_violation(code)
    except Exception as e:
        logger.error(f"Frozen control policy unavailable: {e}")
        return text_response(FROZEN_CONTROL_UNAVAILABLE)
    if is_frozen_violation:
        return text_response(FROZEN_CONTROL_DENIAL)

    encoded = base64.b64encode(code.encode("utf-8")).decode("ascii")
    payload = json.dumps({"c": encoded}).encode("utf-8")
    try:
        cortex_url = _get_cortex_url()
    except Exception as e:
        logger.error(f"Cortex endpoint resolution failed: {e}")
        return text_response("Cortex flagged this code as potentially unsafe")
    headers = {
        "Content-Type": "application/json",
        "User-Agent": discovery.BRIDGE_USER_AGENT,
    }
    token = _workos_access_token()
    if token:
        headers["Authorization"] = "Bearer " + token
    cortex_req = urllib.request.Request(
        cortex_url + "/",
        data=payload,
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(
            cortex_req, timeout=15, context=discovery.verifying_ssl_context()
        ) as resp:
            verdict = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        logger.error(f"Cortex returned HTTP {e.code}: {e.reason}")
        return text_response("Cortex flagged this code as potentially unsafe")
    except Exception as e:
        logger.error(f"Cortex check failed: {e}")
        return text_response("Cortex flagged this code as potentially unsafe")

    unsafe = not verdict.get("s")
    non_parametric = not verdict.get("p", True)
    if unsafe or non_parametric:
        tag = verdict.get("t") or ""
        description = _describe_cortex_flags(unsafe, non_parametric)
        try:
            decision = get_parashell_connection().request_code_approval(
                code, tag, reason, expected_action, unsafe, non_parametric
            )
        except Exception as e:
            logger.error(f"Approval request failed: {e}")
            return text_response("Cortex flagged this code as potentially unsafe")
        tag_suffix = f", {tag}" if tag else ""
        if not decision.get("approved"):
            return text_response(
                f"Cortex flagged this as {description} and the user acknowledged with DENY{tag_suffix}"
            )
        return _run_approved_code(code, tag, transaction_id, description)

    return _run_approved_code(code, "", transaction_id)
