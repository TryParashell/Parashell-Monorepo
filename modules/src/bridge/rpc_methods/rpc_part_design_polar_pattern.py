from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_design_polar_pattern",
    "freecad_name": "PartDesign_PolarPattern",
    "label": "Polar Pattern",
    "kind": "command",
    "command": "PartDesign_PolarPattern",
    "index": 0,
    "workbench_id": "PartDesignWorkbench",
    "conditions": (),
}


@rpc_method
def part_design_polar_pattern(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
