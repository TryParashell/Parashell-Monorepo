from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_design_chamfer",
    "freecad_name": "PartDesign_Chamfer",
    "label": "Chamfer",
    "kind": "command",
    "command": "PartDesign_Chamfer",
    "index": 0,
    "workbench_id": "PartDesignWorkbench",
    "conditions": (),
}


@rpc_method
def part_design_chamfer(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
