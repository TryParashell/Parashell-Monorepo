import json
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, logger, mcp, text_response


@mcp.tool()
def check_interferences(
    ctx: Context,
    doc_name: str,
    obj_names: list[str] | None = None,
    clearance: float = 0.0,
    compute_volume: bool = True,
) -> list[TextContent]:
    """check interferences"""
    try:
        res = get_parashell_connection().check_interferences(
            doc_name, obj_names, clearance, compute_volume
        )
        if not res.get("success"):
            return text_response(f"Failed to check interferences: {res.get('error')}")

        interference_count = int(res.get("interference_count", 0))
        contact_count = int(res.get("contact_count", 0))
        clearance_count = int(res.get("clearance_violation_count", 0))
        solid_count = int(res.get("solid_count", 0))
        missing = res.get("missing_objects", []) or []
        missing_part = f" Missing: {missing}." if missing else ""
        if interference_count == 0 and contact_count == 0 and clearance_count == 0:
            verdict = "No interferences, contacts, or clearance violations detected."
        else:
            verdict = (
                f"{interference_count} interference(s), {contact_count} contact(s), "
                f"{clearance_count} clearance violation(s)."
            )
        header = (
            f"Interference scan of '{res.get('document')}': {solid_count} solid(s) tested. "
            f"{verdict}{missing_part}"
        )
        payload = {k: v for k, v in res.items() if k != "success"}
        return [
            TextContent(type="text", text=header),
            TextContent(
                type="text",
                text=json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            ),
        ]
    except Exception as e:
        logger.error(f"Failed to check interferences: {e}")
        return text_response(f"Failed to check interferences: {e}")
