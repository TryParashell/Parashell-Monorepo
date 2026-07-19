from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, logger, mcp, text_response


@mcp.tool()
def create_document(ctx: Context, name: str) -> list[TextContent]:
    """create document"""
    try:
        res = get_parashell_connection().create_document(name)
        if res["success"]:
            doc_name = res["document_name"]
            if res.get("reused"):
                return text_response(
                    f"Document '{doc_name}' already existed; it is now the active document"
                )
            return text_response(f"Document '{doc_name}' created successfully")
        return text_response(f"Failed to create document: {res['error']}")
    except Exception as e:
        logger.error(f"Failed to create document: {str(e)}")
        return text_response(f"Failed to create document: {str(e)}")
