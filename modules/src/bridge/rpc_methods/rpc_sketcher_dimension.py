from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_dimension",
    "freecad_name": "Sketcher_Dimension",
    "label": "Dimension",
    "kind": "command",
    "command": "Sketcher_Dimension",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": ("single tool=true and separated tools=true",),
}


@rpc_method
def sketcher_dimension(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
