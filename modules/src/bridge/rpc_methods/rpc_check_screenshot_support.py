from __future__ import annotations

from rpc import *


@rpc_method
def check_screenshot_support(self) -> dict[str, Any]:
    def task():
        try:
            supported = _resolve_screenshot_view() is not None
            return {"__ok__": {"supported": bool(supported)}}
        except Exception as e:
            return {"__error__": str(e)}

    rpc_request_queue.put(task)
    res = rpc_response_queue.get(timeout=self.TIMEOUT)
    if isinstance(res, dict) and "__ok__" in res:
        return {"success": True, **res["__ok__"]}
    if isinstance(res, dict) and "__error__" in res:
        return {"success": False, "error": res["__error__"]}
    return {"success": False, "error": str(res)}
