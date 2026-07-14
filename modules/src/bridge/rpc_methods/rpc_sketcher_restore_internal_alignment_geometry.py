from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_restore_internal_alignment_geometry",
    "freecad_name": "Sketcher_RestoreInternalAlignmentGeometry",
    "label": "Toggle Internal Geometry",
    "kind": "command",
    "command": "Sketcher_RestoreInternalAlignmentGeometry",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_restore_internal_alignment_geometry(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
