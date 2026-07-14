from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_clipping_plane_remove_all",
    "freecad_name": "FEM_ClippingPlaneRemoveAll",
    "label": "Remove All Clipping Planes",
    "kind": "command",
    "command": "FEM_ClippingPlaneRemoveAll",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_clipping_plane_remove_all(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
