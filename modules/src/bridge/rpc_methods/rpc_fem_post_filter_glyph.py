from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_post_filter_glyph",
    "freecad_name": "FEM_PostFilterGlyph",
    "label": "Glyph Filter",
    "kind": "command",
    "command": "FEM_PostFilterGlyph",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": ("FC_USE_VTK and FC_USE_VTK_PYTHON",),
}


@rpc_method
def fem_post_filter_glyph(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
