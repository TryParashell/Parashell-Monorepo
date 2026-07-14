from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "assembly_toggle_grounded",
    "freecad_name": "Assembly_ToggleGrounded",
    "label": "Toggle Grounded",
    "kind": "command",
    "command": "Assembly_ToggleGrounded",
    "index": 0,
    "workbench_id": "AssemblyWorkbench",
    "conditions": (),
}


@rpc_method
def assembly_toggle_grounded(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
