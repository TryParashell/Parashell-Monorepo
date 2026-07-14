from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_select_elements_associated_with_constraints",
    "freecad_name": "Sketcher_SelectElementsAssociatedWithConstraints",
    "label": "Select Associated Geometry",
    "kind": "command",
    "command": "Sketcher_SelectElementsAssociatedWithConstraints",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_select_elements_associated_with_constraints(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
