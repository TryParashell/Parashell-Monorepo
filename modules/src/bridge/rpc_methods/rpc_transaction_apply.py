from __future__ import annotations

from rpc import *


@rpc_method
def transaction_apply(self, transaction_id: str) -> dict[str, Any]:
    def task():
        record = None
        try:
            with _txn_lock:
                record = _require_txn(transaction_id)
                status = record["status"]
                if status == TXN_APPLIED:
                    return _txn_ok(
                        transaction=_txn_public(record),
                        applied=record.get("plan")
                        or {"add": [], "change": [], "destroy": []},
                        summary=_txn_summary_counts(
                            record.get("plan")
                            or {"add": [], "change": [], "destroy": []}
                        ),
                        autosave={
                            "name": record["document"],
                            "saved": True,
                            "path": record.get("_backup"),
                            "reason": "already applied",
                        },
                        checkpoint=bool(record.get("_backup")),
                        idempotent=True,
                    )
                if status != TXN_OPEN:
                    return _txn_error(
                        f"Transaction '{transaction_id}' is '{status}' "
                        "(terminal); only open transactions can be applied.",
                        TXN_RESULT_INVALID_STATE,
                    )
            try:
                doc = FreeCAD.getDocument(record["document"])
            except Exception:
                doc = None
            if not doc:
                return _txn_error(
                    f"Document '{record['document']}' not found.",
                    TXN_RESULT_NOT_FOUND,
                )
            try:
                doc.recompute()
            except Exception as e:
                try:
                    doc.abortTransaction()
                    doc.recompute()
                except Exception:
                    pass
                _finalize_txn(record, TXN_CANCELLED)
                return _txn_error(
                    f"Apply aborted: recompute failed ({e}). The change was "
                    "rolled back and the saved file was left untouched.",
                    TXN_RESULT_ERROR,
                )
            diff = _diff_snapshots(record["_before"], _snapshot_doc(doc))
            doc.commitTransaction()
            backup = _write_doc_backup(doc, transaction_id)
            autosave_entry = _autosave_document(doc)
            with _txn_lock:
                record["plan"] = diff
                record["_backup"] = backup
            _finalize_txn(record, TXN_APPLIED)
            return _txn_ok(
                transaction=_txn_public(record),
                applied=diff,
                summary=_txn_summary_counts(diff),
                autosave=autosave_entry,
                checkpoint=bool(backup),
                idempotent=False,
            )
        except TxnError as e:
            return _txn_error(str(e), e.status)
        except Exception as e:
            try:
                doc = FreeCAD.getDocument(record["document"]) if record else None
                if doc is not None:
                    doc.abortTransaction()
            except Exception:
                pass
            return _txn_error(
                f"transaction_apply error: {e}. The saved file was left " "untouched.",
                TXN_RESULT_ERROR,
            )

    rpc_request_queue.put(task)
    res = rpc_response_queue.get(timeout=self.TIMEOUT)
    return _txn_result(res)
