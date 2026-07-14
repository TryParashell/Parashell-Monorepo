from __future__ import annotations

from rpc import *


@rpc_method
def recompute_document(
    self,
    doc_name: str | None = None,
    force: bool = False,
    clear_redo: bool = False,
    soft_timeout: float | None = None,
    async_threshold: float | None = None,
) -> dict[str, Any]:
    soft_timeout = _resolve_recompute_soft_timeout(soft_timeout)
    async_threshold = _resolve_recompute_async_threshold(async_threshold)
    async_threshold = _bound_recompute_async_threshold(async_threshold, self.TIMEOUT)

    try:
        job = _new_recompute_job(
            doc_name=doc_name,
            force=bool(force),
            clear_redo=bool(clear_redo),
            soft_timeout=soft_timeout,
        )
    except RecomputeJobLimitError as e:
        return {"success": False, "error": str(e)}

    def task(response_slot):
        _run_recompute_slice(job, response_slot, async_threshold)

    rpc_request_queue.put(_DeferredGuiTask(task))
    res = rpc_response_queue.get(timeout=self.TIMEOUT)
    if isinstance(res, dict):
        return res
    return {"success": False, "error": str(res)}
