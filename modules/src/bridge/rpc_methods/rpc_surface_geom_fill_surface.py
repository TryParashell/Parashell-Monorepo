from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "surface_geom_fill_surface",
    "freecad_name": "Surface_GeomFillSurface",
    "label": "Fill Boundary Curves",
    "kind": "command",
    "command": "Surface_GeomFillSurface",
    "index": 0,
    "workbench_id": "SurfaceWorkbench",
    "conditions": (),
}


@rpc_method
def surface_geom_fill_surface(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
