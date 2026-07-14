from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "arch_axis_system",
    "freecad_name": "Arch_AxisSystem",
    "label": "Axis System",
    "kind": "command",
    "command": "Arch_AxisSystem",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def arch_axis_system(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
