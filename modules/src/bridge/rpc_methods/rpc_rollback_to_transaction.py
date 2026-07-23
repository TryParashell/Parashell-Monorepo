from __future__ import annotations

from rpc import *


@rpc_method
def rollback_to_transaction(self, transaction_id: str) -> dict[str, Any]:
    def task():
        try:
            with _txn_lock:
                record = _transactions.get(transaction_id)
                if record is None:
                    return _txn_error(
                        f"Transaction '{transaction_id}' not found.",
                        TXN_RESULT_NOT_FOUND,
                    )
                if record["status"] != TXN_APPLIED:
                    return _txn_error(
                        f"Transaction '{transaction_id}' is '{record['status']}'; "
                        "only applied transactions carry a checkpoint that can "
                        "be rolled back to.",
                        TXN_RESULT_INVALID_STATE,
                    )
                backup = record.get("_backup")
                if not backup:
                    return _txn_error(
                        f"Transaction '{transaction_id}' has no checkpoint file; "
                        "it cannot be rolled back to.",
                        TXN_RESULT_NO_CHECKPOINT,
                    )
                doc_name = record["document"]
                active_id = _active_txn_by_doc.get(doc_name)

            if active_id:
                try:
                    open_doc = FreeCAD.getDocument(doc_name)
                except Exception:
                    open_doc = None
                if open_doc is not None:
                    try:
                        open_doc.abortTransaction()
                    except Exception:
                        pass

            restored = _restore_doc_from_backup(doc_name, backup, record.get("_before"))
            target_created = record["created_at"]
            superseded = []
            with _txn_lock:
                for tid, r in _transactions.items():
                    if r["document"] != doc_name or tid == transaction_id:
                        continue
                    if r["status"] == TXN_CANCELLED:
                        continue
                    if r["created_at"] > target_created or tid == active_id:
                        r["status"] = TXN_CANCELLED
                        r["cancelled_at"] = _now_iso()
                        superseded.append(tid)
                _active_txn_by_doc.pop(doc_name, None)
            autosave_entry = _autosave_document(restored)
            return _txn_ok(
                restored_to=transaction_id,
                document=doc_name,
                document_identity_preserved=(restored.Name == doc_name),
                superseded=superseded,
                transaction=_txn_public(record),
                autosave=autosave_entry,
            )
        except TxnError as e:
            return _txn_error(f"{e}. The saved file was left untouched.", e.status)
        except Exception as e:
            return _txn_error(
                f"rollback_to_transaction error: {e}. The saved file was left "
                "untouched.",
                TXN_RESULT_ERROR,
            )

    rpc_request_queue.put(task)
    res = rpc_response_queue.get(timeout=self.TIMEOUT)
    return _txn_result(res)
