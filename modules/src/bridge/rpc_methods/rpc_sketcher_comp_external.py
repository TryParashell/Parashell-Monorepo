from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_comp_external",
    "freecad_name": "Sketcher_CompExternal",
    "label": "External Geometry",
    "kind": "command",
    "command": "Sketcher_CompExternal",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_comp_external(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
