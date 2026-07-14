from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "arch_add",
    "freecad_name": "Arch_Add",
    "label": "Add Component",
    "kind": "command",
    "command": "Arch_Add",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def arch_add(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
