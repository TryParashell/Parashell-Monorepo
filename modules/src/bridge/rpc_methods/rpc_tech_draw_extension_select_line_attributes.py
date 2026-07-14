from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_extension_select_line_attributes",
    "freecad_name": "TechDraw_ExtensionSelectLineAttributes",
    "label": "Select Line Attributes, Cascade Spacing and Delta Distance",
    "kind": "command",
    "command": "TechDraw_ExtensionSelectLineAttributes",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_extension_select_line_attributes(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
