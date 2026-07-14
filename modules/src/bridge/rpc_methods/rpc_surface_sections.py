from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "surface_sections",
    "freecad_name": "Surface_Sections",
    "label": "Sections",
    "kind": "command",
    "command": "Surface_Sections",
    "index": 0,
    "workbench_id": "SurfaceWorkbench",
    "conditions": (),
}


@rpc_method
def surface_sections(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
