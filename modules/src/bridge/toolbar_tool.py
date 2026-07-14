from __future__ import annotations

from mcp.types import TextContent

from bridge import logger, text_response


def toolbar_failure_text(tool_name: str, exc: Exception) -> list[TextContent]:
    logger.error(f"Failed to run toolbar operation {tool_name}: {exc}")
    return text_response(f"Failed to run toolbar operation: {exc}")


def toolbar_result_text(result: object) -> list[TextContent]:
    if not isinstance(result, dict):
        return text_response("Failed to run toolbar operation: invalid bridge response")
    if not result.get("success"):
        return text_response(
            f"Failed to run toolbar operation: {result.get('error', 'unknown error')}"
        )
    label = result.get("label") or result.get("tool_name") or "toolbar operation"
    if result.get("kind") == "color_widget":
        action = "cleared" if result.get("clear") else "set"
        count = int(result.get("affected", 0))
        return text_response(f"{label} {action} for {count} selected cell range(s)")
    return text_response(f"{label} started")
