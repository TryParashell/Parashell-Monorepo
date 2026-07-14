from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_design_linear_pattern",
    "freecad_name": "PartDesign_LinearPattern",
    "label": "Linear Pattern",
    "kind": "command",
    "command": "PartDesign_LinearPattern",
    "index": 0,
    "workbench_id": "PartDesignWorkbench",
    "conditions": (),
}


@rpc_method
def part_design_linear_pattern(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
