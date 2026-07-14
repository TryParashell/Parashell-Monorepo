from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "std_save",
    "freecad_name": "Std_Save",
    "label": "Save",
    "kind": "command",
    "command": "Std_Save",
    "index": 0,
    "workbench_id": None,
    "conditions": (),
}


@rpc_method
def std_save(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
