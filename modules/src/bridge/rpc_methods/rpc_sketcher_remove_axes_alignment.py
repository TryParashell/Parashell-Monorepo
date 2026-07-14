from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_remove_axes_alignment",
    "freecad_name": "Sketcher_RemoveAxesAlignment",
    "label": "Remove Axes Alignment",
    "kind": "command",
    "command": "Sketcher_RemoveAxesAlignment",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_remove_axes_alignment(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
