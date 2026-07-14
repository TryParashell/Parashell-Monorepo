from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_rich_text_annotation",
    "freecad_name": "TechDraw_RichTextAnnotation",
    "label": "Rich Text Annotation",
    "kind": "command",
    "command": "TechDraw_RichTextAnnotation",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_rich_text_annotation(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
