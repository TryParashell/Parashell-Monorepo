import json
from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from bridge import (
    ToolResponse,
    add_screenshot_if_available,
    get_parashell_connection,
    logger,
    mcp,
    state,
    text_response,
)


def _format_recompute_report(res: dict) -> str:
    status = res.get("status", "complete" if res.get("success") else "error")
    results = res.get("results", []) or []
    total_recomputed = sum(int(r.get("objects_recomputed", 0)) for r in results)
    total_unhealthy = sum(int(r.get("unhealthy_count", 0)) for r in results)
    objects_total = res.get("objects_total")
    elapsed = res.get("elapsed_seconds")

    if status == "timed_out":
        stuck = res.get("stuck_on") or {}
        header = (
            "Recompute hit its soft timeout "
            f"({res.get('soft_timeout', '?')}s) after {elapsed}s. "
            f"{total_recomputed}/{objects_total} object(s) recomputed. "
        )
        if stuck:
            header += (
                f"Stalled on '{stuck.get('name')}' "
                f"({stuck.get('type_id')}) in '{stuck.get('document')}'. "
            )
        header += (
            "This object is the prime suspect for the slow/stuck recompute; "
            "inspect or simplify it (spreadsheet expression/alias chains are a "
            "common cause) and retry."
        )
        return header

    if status == "running":
        return (
            f"Recompute is still running (job_id '{res.get('job_id')}'). "
            f"{total_recomputed}/{objects_total} object(s) done after {elapsed}s. "
            "It exceeded the async threshold and is now continuing in the "
            "background. Poll it with recompute_status(job_id) instead of "
            "blocking."
        )

    doc_summaries = ", ".join(
        f"{r.get('document', '?')}: {r.get('objects_recomputed', 0)} recomputed, "
        f"{r.get('unhealthy_count', 0)} unhealthy"
        for r in results
    )
    return (
        f"Recompute complete across {len(results)} document(s) in {elapsed}s. "
        f"Total objects recomputed: {total_recomputed}. "
        f"Total unhealthy objects: {total_unhealthy}. "
        f"[{doc_summaries}]"
    )


@mcp.tool()
def recompute_document(
    ctx: Context,
    doc_name: str | None = None,
    force: bool = False,
    clear_redo: bool = False,
    soft_timeout: float | None = None,
    async_threshold: float | None = None,
) -> list[TextContent | ImageContent]:
    """Recompute a document object-by-object in dependency order.

    Reports per-object health when it finishes. If it exceeds soft_timeout it
    returns a partial-progress report naming the object it stalled on instead of
    hanging. If it exceeds async_threshold it returns a job_id you can poll with
    recompute_status instead of blocking. soft_timeout and async_threshold are in
    seconds; leave them None to use the configured defaults.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.recompute_document(
            doc_name, force, clear_redo, soft_timeout, async_threshold
        )
        screenshot = parashell.get_active_screenshot()
        if res.get("success"):
            header = _format_recompute_report(res)
            response: ToolResponse = [
                TextContent(type="text", text=header),
                TextContent(
                    type="text",
                    text=json.dumps(res, ensure_ascii=False, indent=2, default=str),
                ),
            ]
        else:
            response = text_response(f"Failed to recompute: {res.get('error')}")
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to recompute: {e}")
        return text_response(f"Failed to recompute: {e}")
