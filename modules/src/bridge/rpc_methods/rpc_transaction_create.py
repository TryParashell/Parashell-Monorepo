from __future__ import annotations

from rpc import *


@rpc_method
def transaction_create(
    self, doc_name: str, label: str | None = None, reason: str | None = None
) -> dict[str, Any]:
    def task():
        backup = None
        try:
            try:
                doc = FreeCAD.getDocument(doc_name)
            except Exception:
                doc = None
            if not doc:
                return _txn_error(
                    f"Document '{doc_name}' not found.", TXN_RESULT_NOT_FOUND
                )
            with _txn_lock:
                active_id = _active_txn_by_doc.get(doc_name)
                active = _transactions.get(active_id) if active_id else None
                if active is not None and active["status"] == TXN_OPEN:
                    return _txn_error(
                        f"Document '{doc_name}' already has an open transaction "
                        f"'{active_id}'. Apply or cancel it before creating "
                        "another.",
                        TXN_RESULT_CONTENTION,
                    )
                txn_id = _word_id()
                before = _snapshot_doc(doc)
                backup = _write_doc_backup(doc, txn_id)
                if not _checkpoint_exists(backup):
                    return _txn_error(
                        f"Transaction '{txn_id}' could not create a pre-change "
                        "checkpoint.",
                        TXN_RESULT_NO_CHECKPOINT,
                    )
                try:
                    doc.UndoMode = 1
                except Exception:
                    pass
                doc.openTransaction(txn_id)
                record = {
                    "id": txn_id,
                    "document": doc.Name,
                    "label": label or "Transaction",
                    "reason": reason or "",
                    "status": TXN_OPEN,
                    "created_at": _now_iso(),
                    "applied_at": None,
                    "cancelled_at": None,
                    "operations": [],
                    "plan": None,
                    "_before": before,
                    "_backup": backup,
                }
                _transactions[txn_id] = record
                _active_txn_by_doc[doc_name] = txn_id
                return _txn_ok(transaction=_txn_public(record))
        except Exception as e:
            _remove_checkpoint(backup)
            return _txn_error(f"transaction_create error: {e}", TXN_RESULT_ERROR)

    rpc_request_queue.put(task)
    res = rpc_response_queue.get(timeout=self.TIMEOUT)
    return _txn_result(res)
