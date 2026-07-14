from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "arch_building",
    "freecad_name": "Arch_Building",
    "label": "Building",
    "kind": "command",
    "command": "Arch_Building",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def arch_building(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
