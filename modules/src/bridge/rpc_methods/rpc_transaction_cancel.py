from __future__ import annotations

from rpc import *


@rpc_method
def transaction_cancel(self, transaction_id: str) -> dict[str, Any]:
    def task():
        try:
            with _txn_lock:
                record = _require_txn(transaction_id)
                status = record["status"]
                if status == TXN_CANCELLED:
                    return _txn_ok(
                        transaction=_txn_public(record),
                        idempotent=True,
                        status=TXN_RESULT_ALREADY_CANCELLED,
                    )
                if status == TXN_APPLIED:
                    return _txn_error(
                        f"Transaction '{transaction_id}' is already applied and "
                        "is a terminal, immutable record. To reverse it, use "
                        "rollback_to_transaction with this transaction id.",
                        TXN_RESULT_INVALID_STATE,
                    )
            try:
                doc = FreeCAD.getDocument(record["document"])
            except Exception:
                doc = None
            if not doc:
                _finalize_txn(record, TXN_CANCELLED)
                return _txn_error(
                    f"Document '{record['document']}' not found; the "
                    "transaction was marked cancelled.",
                    TXN_RESULT_NOT_FOUND,
                )
            try:
                doc.abortTransaction()
                doc.recompute()
            except Exception:
                pass
            _remove_checkpoint(record.get("_backup"))
            record["_backup"] = None
            _finalize_txn(record, TXN_CANCELLED)
            return _txn_ok(transaction=_txn_public(record), idempotent=False)
        except TxnError as e:
            return _txn_error(str(e), e.status)
        except Exception as e:
            return _txn_error(f"transaction_cancel error: {e}", TXN_RESULT_ERROR)

    rpc_request_queue.put(task)
    res = rpc_response_queue.get(timeout=self.TIMEOUT)
    return _txn_result(res)
