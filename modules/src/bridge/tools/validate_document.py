import json
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, logger, mcp, text_response


@mcp.tool()
def validate_document(
    ctx: Context,
    doc_name: str,
    deep_geometry: bool = False,
    run_bop_check: bool = False,
) -> list[TextContent]:
    """validate document"""
    try:
        res = get_parashell_connection().validate_document(
            doc_name, deep_geometry, run_bop_check
        )
        if not res.get("success"):
            return text_response(f"Failed to validate document: {res.get('error')}")

        problems = res.get("problem_summary", []) or []
        if res.get("valid"):
            verdict = "Document is valid: no problems detected."
        else:
            verdict = "Problems found: " + "; ".join(problems) + "."
        header = (
            f"Validation of '{res.get('document')}' ({res.get('object_count', 0)} object(s)). "
            f"{verdict}"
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
        logger.error(f"Failed to validate document: {e}")
        return text_response(f"Failed to validate document: {e}")
