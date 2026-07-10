from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import json_response, logger, mcp, state, text_response


@mcp.tool()
def list_view_baselines(ctx: Context) -> list[TextContent]:
    """List the labels currently stored by capture_view_baseline.

    Returns the set of identifiers that compare_views can reference.
    """
    try:
        return json_response(
            {
                "count": len(state.view_baselines),
                "labels": sorted(state.view_baselines.keys()),
            }
        )
    except Exception as e:
        logger.error(f"Failed to list view baselines: {e}")
        return text_response(f"Failed to list view baselines: {e}")
