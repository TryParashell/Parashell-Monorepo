from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "arch_remove",
    "freecad_name": "Arch_Remove",
    "label": "Remove Component",
    "kind": "command",
    "command": "Arch_Remove",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def arch_remove(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
