import json
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, logger, mcp, text_response


@mcp.tool()
def check_objects(
    ctx: Context,
    doc_name: str,
    obj_names: list[str] | None = None,
    only_unhealthy: bool = False,
) -> list[TextContent]:
    """check objects"""
    try:
        res = get_parashell_connection().check_objects(
            doc_name, obj_names, only_unhealthy
        )
        if not res.get("success"):
            return text_response(f"Failed to check objects: {res.get('error')}")

        unhealthy_count = int(res.get("unhealthy_count", 0))
        checked_count = int(res.get("checked_count", 0))
        object_count = int(res.get("object_count", 0))
        missing = res.get("missing_objects", []) or []
        missing_part = f" Missing: {missing}." if missing else ""
        verdict = (
            "All checked objects are healthy."
            if unhealthy_count == 0
            else f"{unhealthy_count} unhealthy object(s) detected."
        )

        header = (
            f"Health scan of '{res.get('document')}': checked {checked_count} of "
            f"{object_count} object(s). {verdict}{missing_part}"
        )
        payload = {
            "document": res.get("document"),
            "object_count": object_count,
            "checked_count": checked_count,
            "unhealthy_count": unhealthy_count,
            "missing_objects": missing,
            "objects": res.get("objects", []),
        }
        return [
            TextContent(type="text", text=header),
            TextContent(
                type="text",
                text=json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            ),
        ]
    except Exception as e:
        logger.error(f"Failed to check objects: {e}")
        return text_response(f"Failed to check objects: {e}")
