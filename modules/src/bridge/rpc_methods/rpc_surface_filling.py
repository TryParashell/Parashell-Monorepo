from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "surface_filling",
    "freecad_name": "Surface_Filling",
    "label": "Filling",
    "kind": "command",
    "command": "Surface_Filling",
    "index": 0,
    "workbench_id": "SurfaceWorkbench",
    "conditions": (),
}


@rpc_method
def surface_filling(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
