from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_segmentation_best_fit",
    "freecad_name": "Mesh_SegmentationBestFit",
    "label": "Segmentation From Best-Fit Surfaces",
    "kind": "command",
    "command": "Mesh_SegmentationBestFit",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_segmentation_best_fit(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
