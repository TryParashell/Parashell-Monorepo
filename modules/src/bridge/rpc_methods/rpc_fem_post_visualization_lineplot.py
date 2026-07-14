from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_post_visualization_lineplot",
    "freecad_name": "FEM_PostVisualizationLineplot",
    "label": "Create Lineplot",
    "kind": "command",
    "command": "FEM_PostVisualizationLineplot",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_post_visualization_lineplot(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
