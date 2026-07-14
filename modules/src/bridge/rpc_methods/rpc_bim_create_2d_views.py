from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_create_2d_views",
    "freecad_name": "BIM_Create2DViews",
    "label": "Create 2D Views",
    "kind": "command",
    "command": "BIM_Create2DViews",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_create_2d_views(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
