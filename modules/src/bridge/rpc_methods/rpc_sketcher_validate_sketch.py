from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_validate_sketch",
    "freecad_name": "Sketcher_ValidateSketch",
    "label": "Validate Sketch",
    "kind": "command",
    "command": "Sketcher_ValidateSketch",
    "index": 0,
    "workbench_id": "PartDesignWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_validate_sketch(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
