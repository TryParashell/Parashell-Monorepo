from __future__ import annotations

from rpc import *


@rpc_method
def transaction_delete(self, transaction_id: str) -> dict[str, Any]:
    with _txn_lock:
        record = _transactions.get(transaction_id)
        if record is None:
            return {
                "success": False,
                "status": TXN_RESULT_NOT_FOUND,
                "found": False,
                "transaction_id": transaction_id,
                "error": (
                    f"No transaction '{transaction_id}' exists. It was never "
                    "created or has already been deleted."
                ),
            }
        if record["status"] != TXN_CANCELLED:
            return {
                "success": False,
                "status": TXN_RESULT_INVALID_STATE,
                "transaction_id": transaction_id,
                "current_status": record["status"],
                "error": (
                    f"Transaction '{transaction_id}' is '{record['status']}'; "
                    "only cancelled transactions can be deleted. Cancel it "
                    "first, or use rollback_to_transaction for applied ones."
                ),
            }
        _remove_checkpoint(record.get("_backup"))
        _transactions.pop(transaction_id, None)
        if _active_txn_by_doc.get(record["document"]) == transaction_id:
            _active_txn_by_doc.pop(record["document"], None)
        return {
            "success": True,
            "status": TXN_RESULT_OK,
            "deleted": transaction_id,
            "document": record["document"],
        }
