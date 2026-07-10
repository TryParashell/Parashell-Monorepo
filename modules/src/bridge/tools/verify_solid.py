import json
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, logger, mcp, text_response


@mcp.tool()
def verify_solid(
    ctx: Context,
    doc_name: str,
    target: str,
    samples: int = 8,
    tolerance: float = 1e-7,
    expected_solids: int = 1,
    min_fill_ratio: float = 0.0,
    max_volume_discrepancy: float = 0.25,
) -> list[TextContent]:
    """verify solid"""
    try:
        res = get_parashell_connection().verify_solid(
            doc_name,
            target,
            samples,
            tolerance,
            expected_solids,
            min_fill_ratio,
            max_volume_discrepancy,
        )
        if not res.get("success"):
            return text_response(f"Failed to verify solid: {res.get('error')}")

        metrics = res.get("metrics") or {}
        passed = res.get("passed")
        failures = res.get("failures") or []
        warnings = res.get("warnings") or []
        volume = metrics.get("volume")
        vol_text = f"{volume:.6g}" if isinstance(volume, (int, float)) else "n/a"
        fill = metrics.get("fill_ratio")
        fill_text = f"{fill * 100:.1f}%" if isinstance(fill, (int, float)) else "n/a"
        inside = metrics.get("inside_points")
        grid = metrics.get("grid_points")
        status = "PASS" if passed else "FAIL"
        header = (
            f"verify_solid {status} for '{res.get('object')}': "
            f"solids={metrics.get('solid_count')}, volume={vol_text} mm^3, "
            f"fill={fill_text}, interior samples {inside}/{grid}, "
            f"{len(failures)} failure(s), {len(warnings)} warning(s)."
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
        logger.error(f"Failed to verify solid: {e}")
        return text_response(f"Failed to verify solid: {e}")
