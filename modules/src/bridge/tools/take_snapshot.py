import json
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, logger, mcp, text_response


@mcp.tool()
def take_snapshot(
    ctx: Context,
    doc_name: str,
    include_subelements: bool = False,
) -> list[TextContent]:
    """snapshot visible objects"""
    try:
        res = get_parashell_connection().take_snapshot(doc_name, include_subelements)
        if not res.get("success"):
            return text_response(f"Failed to take snapshot: {res.get('error')}")

        index = res.get("index", []) or []
        tree = res.get("tree", []) or []
        header = (
            f"Snapshot of '{res.get('document')}': {res.get('object_count', 0)} object(s), "
            f"{len(index)} uid entries (subelements={'on' if include_subelements else 'off'})."
        )
        payload = {
            "document": res.get("document"),
            "object_count": res.get("object_count", 0),
            "include_subelements": bool(res.get("include_subelements")),
            "tree": tree,
            "index": index,
        }
        return [
            TextContent(type="text", text=header),
            TextContent(
                type="text",
                text=json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            ),
        ]
    except Exception as e:
        logger.error(f"Failed to take snapshot: {e}")
        return text_response(f"Failed to take snapshot: {e}")
