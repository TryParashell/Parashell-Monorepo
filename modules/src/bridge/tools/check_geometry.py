import json
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, logger, mcp, text_response


@mcp.tool()
def check_geometry(
    ctx: Context,
    doc_name: str,
    obj_names: list[str] | None = None,
    run_bop_check: bool = True,
    min_edge_length: float = 1e-7,
    min_face_area: float = 1e-9,
    only_invalid: bool = False,
) -> list[TextContent]:
    """check geometry"""
    try:
        res = get_parashell_connection().check_geometry(
            doc_name,
            obj_names,
            run_bop_check,
            min_edge_length,
            min_face_area,
            only_invalid,
        )
        if not res.get("success"):
            return text_response(f"Failed to check geometry: {res.get('error')}")

        invalid_count = int(res.get("invalid_count", 0))
        checked_count = int(res.get("checked_count", 0))
        missing = res.get("missing_objects", []) or []
        no_shape = res.get("objects_without_shape", []) or []
        missing_part = f" Missing: {missing}." if missing else ""
        no_shape_part = f" No shape: {no_shape}." if no_shape else ""
        verdict = (
            "All checked shapes are geometrically valid."
            if invalid_count == 0
            else f"{invalid_count} object(s) have geometry problems."
        )
        header = (
            f"Geometry scan of '{res.get('document')}': checked {checked_count} "
            f"shape(s). {verdict}{missing_part}{no_shape_part}"
        )
        payload = {
            "document": res.get("document"),
            "checked_count": checked_count,
            "invalid_count": invalid_count,
            "missing_objects": missing,
            "objects_without_shape": no_shape,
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
        logger.error(f"Failed to check geometry: {e}")
        return text_response(f"Failed to check geometry: {e}")
