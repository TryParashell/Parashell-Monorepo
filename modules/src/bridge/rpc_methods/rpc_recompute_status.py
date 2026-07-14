from __future__ import annotations

from rpc import *


@rpc_method
def recompute_status(self, job_id: str) -> dict[str, Any]:
    snapshot = _recompute_job_snapshot(job_id)
    if snapshot is None:
        return {
            "success": False,
            "error": f"No recompute job with id '{job_id}'.",
        }
    return {"success": True, **snapshot}
