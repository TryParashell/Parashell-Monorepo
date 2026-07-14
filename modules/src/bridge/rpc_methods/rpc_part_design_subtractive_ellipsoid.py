from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_design_subtractive_ellipsoid",
    "freecad_name": "PartDesign_SubtractiveEllipsoid",
    "label": "Subtractive Ellipsoid",
    "kind": "command",
    "command": "PartDesign_SubtractiveEllipsoid",
    "index": 0,
    "workbench_id": "PartDesignWorkbench",
    "conditions": (),
}


@rpc_method
def part_design_subtractive_ellipsoid(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
