from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, json_response, logger, mcp, text_response


@mcp.tool()
def list_documents(ctx: Context) -> list[TextContent]:
    """Get the list of currently open documents in Parashell."""
    try:
        return json_response(get_parashell_connection().list_documents())
    except Exception as e:
        logger.error(f"Failed to list documents: {e}")
        return text_response(f"Failed to list documents: {e}")
