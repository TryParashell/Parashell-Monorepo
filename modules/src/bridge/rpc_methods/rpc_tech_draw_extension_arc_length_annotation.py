from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_extension_arc_length_annotation",
    "freecad_name": "TechDraw_ExtensionArcLengthAnnotation",
    "label": "Arc Length Annotation",
    "kind": "command",
    "command": "TechDraw_ExtensionArcLengthAnnotation",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": ("SeparatedDimensioningTools=true",),
}


@rpc_method
def tech_draw_extension_arc_length_annotation(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
