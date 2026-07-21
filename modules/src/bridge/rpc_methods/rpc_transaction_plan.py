from __future__ import annotations

from rpc import *


@rpc_method
def transaction_plan(self, transaction_id: str) -> dict[str, Any]:
    def task():
        try:
            with _txn_lock:
                record = _transactions.get(transaction_id)
                if record is None:
                    return _txn_error(
                        f"Transaction '{transaction_id}' not found.",
                        TXN_RESULT_NOT_FOUND,
                    )
                status = record["status"]
            if status == TXN_OPEN:
                try:
                    doc = FreeCAD.getDocument(record["document"])
                except Exception:
                    doc = None
                if not doc:
                    return _txn_error(
                        f"Document '{record['document']}' not found.",
                        TXN_RESULT_NOT_FOUND,
                    )
                diff = _diff_snapshots(record["_before"], _snapshot_doc(doc))
                with _txn_lock:
                    record["plan"] = diff
                actionable = True
                note = "Open transaction; this plan reflects staged edits."
            else:
                diff = record.get("plan") or {
                    "add": [],
                    "change": [],
                    "destroy": [],
                }
                actionable = False
                note = (
                    f"Transaction is '{status}' (terminal); this plan is a "
                    "historical record and cannot be applied."
                )
            return _txn_ok(
                transaction=_txn_public(record),
                plan=diff,
                summary=_txn_summary_counts(diff),
                transaction_status=status,
                actionable=actionable,
                note=note,
            )
        except TxnError as e:
            return _txn_error(str(e), e.status)
        except Exception as e:
            return _txn_error(f"transaction_plan error: {e}", TXN_RESULT_ERROR)

    rpc_request_queue.put(task)
    res = rpc_response_queue.get(timeout=self.TIMEOUT)
    return _txn_result(res)
