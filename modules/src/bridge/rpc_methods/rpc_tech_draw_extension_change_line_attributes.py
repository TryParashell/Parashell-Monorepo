from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_extension_change_line_attributes",
    "freecad_name": "TechDraw_ExtensionChangeLineAttributes",
    "label": "Change Line Attributes",
    "kind": "command",
    "command": "TechDraw_ExtensionChangeLineAttributes",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_extension_change_line_attributes(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
