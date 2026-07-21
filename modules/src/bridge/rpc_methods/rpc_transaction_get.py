from __future__ import annotations

from rpc import *


@rpc_method
def transaction_get(self, transaction_id: str) -> dict[str, Any]:
    with _txn_lock:
        record = _transactions.get(transaction_id)
        if record is None:
            return {
                "success": True,
                "status": TXN_RESULT_NOT_FOUND,
                "found": False,
                "transaction_id": transaction_id,
                "message": (
                    f"No transaction '{transaction_id}' exists. It was never "
                    "created or has been deleted."
                ),
            }
        return {
            "success": True,
            "status": TXN_RESULT_OK,
            "found": True,
            "transaction": _txn_public(record),
        }
