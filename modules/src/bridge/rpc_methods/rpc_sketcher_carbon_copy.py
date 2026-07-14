from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_carbon_copy",
    "freecad_name": "Sketcher_CarbonCopy",
    "label": "Carbon Copy",
    "kind": "command",
    "command": "Sketcher_CarbonCopy",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_carbon_copy(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
