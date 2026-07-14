from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, logger, mcp, text_response
from toolbar_catalog import TOOLBAR_OPERATIONS


def _result_text(result: object) -> list[TextContent]:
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


def _run(tool_name: str, color: list[float] | None = None, clear: bool = False):
    try:
        return _result_text(
            get_parashell_connection().run_toolbar_operation(tool_name, color, clear)
        )
    except Exception as exc:
        logger.error(f"Failed to run toolbar operation {tool_name}: {exc}")
        return text_response(f"Failed to run toolbar operation: {exc}")


def _make_command_tool(operation: dict[str, object]):
    tool_name = str(operation["tool_name"])

    def command_tool(ctx: Context) -> list[TextContent]:
        return _run(tool_name)

    command_tool.__name__ = tool_name
    command_tool.__qualname__ = tool_name
    command_tool.__doc__ = str(operation["description"])
    command_tool.__annotations__ = {"ctx": Context, "return": list[TextContent]}
    return mcp.tool(name=tool_name)(command_tool)


def _make_color_tool(operation: dict[str, object]):
    tool_name = str(operation["tool_name"])

    def color_tool(
        ctx: Context,
        color: list[float] | None = None,
        clear: bool = False,
    ) -> list[TextContent]:
        return _run(tool_name, color, clear)

    color_tool.__name__ = tool_name
    color_tool.__qualname__ = tool_name
    color_tool.__doc__ = str(operation["description"])
    color_tool.__annotations__ = {
        "ctx": Context,
        "color": list[float] | None,
        "clear": bool,
        "return": list[TextContent],
    }
    return mcp.tool(name=tool_name)(color_tool)


def register_toolbar_operations() -> tuple[object, ...]:
    tools = []
    for operation in TOOLBAR_OPERATIONS:
        if operation["kind"] == "color_widget":
            tools.append(_make_color_tool(operation))
        else:
            tools.append(_make_command_tool(operation))
    return tuple(tools)


REGISTERED_TOOLBAR_OPERATIONS = register_toolbar_operations()
