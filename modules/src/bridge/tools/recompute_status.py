import json
from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from bridge import (
    ToolResponse,
    get_parashell_connection,
    logger,
    mcp,
    text_response,
)


def _format_recompute_status(res: dict) -> str:
    status = res.get("status", "unknown")
    job_id = res.get("job_id", "?")
    recomputed = res.get("objects_recomputed", 0)
    total = res.get("objects_total", "?")
    elapsed = res.get("elapsed_seconds")

    if status == "running":
        current = res.get("current_object")
        suffix = f" Currently on '{current}'." if current else ""
        return (
            f"Recompute job '{job_id}' is still running: "
            f"{recomputed}/{total} object(s) done after {elapsed}s.{suffix} "
            "Poll again shortly."
        )
    if status == "timed_out":
        stuck = res.get("stuck_on") or {}
        stuck_txt = (
            f" Stalled on '{stuck.get('name')}' ({stuck.get('type_id')})."
            if stuck
            else ""
        )
        return (
            f"Recompute job '{job_id}' hit its soft timeout after {elapsed}s: "
            f"{recomputed}/{total} object(s) recomputed.{stuck_txt}"
        )
    if status == "error":
        return f"Recompute job '{job_id}' failed: {res.get('error')}"
    return (
        f"Recompute job '{job_id}' complete: {recomputed}/{total} "
        f"object(s) recomputed in {elapsed}s."
    )


@mcp.tool()
def recompute_status(
    ctx: Context,
    job_id: str,
) -> list[TextContent | ImageContent]:
    """Poll the status of an asynchronous recompute_document job.

    Pass the job_id returned by recompute_document when a recompute exceeded the
    async threshold. Reports progress (objects done, current object), the stalled
    object on a soft timeout, or the final per-document result when complete.
    """
    try:
        parashell = get_parashell_connection()
        res = parashell.recompute_status(job_id)
        if not res.get("success") and res.get("error"):
            return text_response(f"Failed to get recompute status: {res.get('error')}")
        header = _format_recompute_status(res)
        response: ToolResponse = [
            TextContent(type="text", text=header),
            TextContent(
                type="text",
                text=json.dumps(res, ensure_ascii=False, indent=2, default=str),
            ),
        ]
        return response
    except Exception as e:
        logger.error(f"Failed to get recompute status: {e}")
        return text_response(f"Failed to get recompute status: {e}")
