import json
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, logger, mcp, text_response


@mcp.tool()
def get_feature_tree(
    ctx: Context,
    doc_name: str,
    body_name: str | None = None,
    include_orphans: bool = True,
) -> list[TextContent]:
    """get feature tree"""
    try:
        res = get_parashell_connection().get_feature_tree(
            doc_name, body_name, include_orphans
        )
        if not res.get("success"):
            return text_response(f"Failed to get feature tree: {res.get('error')}")

        bodies = res.get("bodies", []) or []
        orphans = res.get("orphan_features", []) or []
        body_summary = (
            ", ".join(
                f"{b.get('name')}: {b.get('feature_count', 0)} features, "
                f"{b.get('sketch_count', 0)} sketches"
                for b in bodies
            )
            or "no PartDesign bodies"
        )

        header = (
            f"Feature tree for '{res.get('document')}': {len(bodies)} body(ies) "
            f"[{body_summary}], {len(orphans)} orphan feature(s)."
        )
        payload = {
            "document": res.get("document"),
            "body_count": len(bodies),
            "bodies": bodies,
            "orphan_features": orphans,
        }
        return [
            TextContent(type="text", text=header),
            TextContent(
                type="text",
                text=json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            ),
        ]
    except Exception as e:
        logger.error(f"Failed to get feature tree: {e}")
        return text_response(f"Failed to get feature tree: {e}")
