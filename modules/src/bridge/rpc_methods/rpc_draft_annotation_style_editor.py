from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_annotation_style_editor",
    "freecad_name": "Draft_AnnotationStyleEditor",
    "label": "Annotation Styles",
    "kind": "command",
    "command": "Draft_AnnotationStyleEditor",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_annotation_style_editor(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
