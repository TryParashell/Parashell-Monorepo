from __future__ import annotations

from rpc import *


@rpc_method
def execute_code(self, code: str, transaction_id: str) -> dict[str, Any]:
    try:
        with _txn_lock:
            _resolve_open_txn(transaction_id)
    except TxnError as e:
        return {"success": False, "status": e.status, "error": str(e)}
    try:
        is_frozen_violation = frozen_control_violation(code)
    except Exception:
        return {"success": False, "error": frozen_control.UNAVAILABLE}
    if is_frozen_violation:
        return {"success": False, "error": frozen_control.DENIAL}
    output_buffer = io.StringIO()

    def task():
        _engage_viewport_lock()
        record = _transactions.get(transaction_id)
        doc_name = record["document"] if record else None
        doc = FreeCAD.getDocument(doc_name) if doc_name else None
        try:
            pre_names = {o.Name for o in doc.Objects} if doc is not None else set()
        except Exception:
            pre_names = set()
        exec_globals = dict(globals())
        exec_globals["FreeCAD"] = FreeCAD
        exec_globals["App"] = FreeCAD
        exec_globals["FreeCADGui"] = FreeCADGui
        exec_globals["Gui"] = FreeCADGui
        if doc is not None:
            exec_globals["doc"] = doc
        try:
            with contextlib.redirect_stdout(output_buffer):
                exec(code, exec_globals)  # nosec B102 - Cortex-gated agent code path.
            FreeCAD.Console.PrintMessage("Python code executed successfully.\n")
            return True
        except Exception:
            captured = output_buffer.getvalue()
            detail = "Error executing Python code:\n" + traceback.format_exc()
            if captured:
                detail += "\nCaptured output before error:\n" + captured
            removed = _revert_added_objects(doc, pre_names)
            if removed:
                detail += (
                    "\nReverted this call's partial edits ("
                    + ", ".join(removed)
                    + "). Earlier successful edits in this open transaction were "
                    "preserved; cancel the transaction explicitly to discard them."
                )
            else:
                detail += (
                    "\nNo objects were added by this failed call, so nothing was "
                    "discarded. Earlier successful edits in this open transaction "
                    "were preserved; cancel the transaction explicitly to discard "
                    "them."
                )
            return detail
        finally:
            _release_viewport_lock()

    rpc_request_queue.put(task)
    res = rpc_response_queue.get(timeout=self.TIMEOUT)
    if res is True:
        record = _transactions.get(transaction_id)
        doc_name = record["document"] if record else None
        _record_txn_operation(
            transaction_id,
            doc_name,
            "execute_code",
            {"bytes": len(code.encode("utf-8"))},
        )
        return {
            "success": True,
            "message": "Python code executed.\nOutput:\n" + output_buffer.getvalue(),
        }
    return {"success": False, "error": res}
