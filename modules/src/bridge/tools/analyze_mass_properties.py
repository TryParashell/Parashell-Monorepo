import json
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, logger, mcp, text_response


@mcp.tool()
def analyze_mass_properties(
    ctx: Context,
    doc_name: str,
    target: str,
    density: float | None = None,
) -> list[TextContent]:
    """analyze mass properties"""
    try:
        res = get_parashell_connection().analyze_mass_properties(
            doc_name, target, density
        )
        if not res.get("success"):
            return text_response(
                f"Failed to analyze mass properties: {res.get('error')}"
            )

        volume = res.get("volume")
        mass = res.get("mass")
        com = res.get("center_of_mass") or {}
        com_text = (
            f"({com.get('x', 0):.3f}, {com.get('y', 0):.3f}, {com.get('z', 0):.3f})"
            if com
            else "n/a"
        )
        mass_text = f", mass={mass:.6g}" if mass is not None else ""
        vol_text = f"{volume:.6g}" if isinstance(volume, (int, float)) else "n/a"
        header = (
            f"Mass properties of '{res.get('object')}': volume={vol_text} mm^3, "
            f"center_of_mass={com_text}{mass_text}."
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
        logger.error(f"Failed to analyze mass properties: {e}")
        return text_response(f"Failed to analyze mass properties: {e}")
