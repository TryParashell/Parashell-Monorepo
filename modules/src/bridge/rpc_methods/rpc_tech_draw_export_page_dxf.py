from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_export_page_dxf",
    "freecad_name": "TechDraw_ExportPageDXF",
    "label": "Export Page as DXF",
    "kind": "command",
    "command": "TechDraw_ExportPageDXF",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_export_page_dxf(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
