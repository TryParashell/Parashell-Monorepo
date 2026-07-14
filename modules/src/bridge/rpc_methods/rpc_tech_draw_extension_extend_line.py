from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_extension_extend_line",
    "freecad_name": "TechDraw_ExtensionExtendLine",
    "label": "Extend Line",
    "kind": "command",
    "command": "TechDraw_ExtensionExtendLine",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_extension_extend_line(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
