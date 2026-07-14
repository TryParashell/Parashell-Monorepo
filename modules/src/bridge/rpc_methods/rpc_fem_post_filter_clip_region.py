from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_post_filter_clip_region",
    "freecad_name": "FEM_PostFilterClipRegion",
    "label": "Region Clip Filter",
    "kind": "command",
    "command": "FEM_PostFilterClipRegion",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": ("FC_USE_VTK",),
}


@rpc_method
def fem_post_filter_clip_region(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
