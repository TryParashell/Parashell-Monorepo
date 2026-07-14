from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_design_comp_sketches",
    "freecad_name": "PartDesign_CompSketches",
    "label": "Create Datum",
    "kind": "command",
    "command": "PartDesign_CompSketches",
    "index": 0,
    "workbench_id": "PartDesignWorkbench",
    "conditions": (),
}


@rpc_method
def part_design_comp_sketches(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
