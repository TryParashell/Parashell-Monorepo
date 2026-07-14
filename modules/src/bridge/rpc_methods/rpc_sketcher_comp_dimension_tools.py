from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_comp_dimension_tools",
    "freecad_name": "Sketcher_CompDimensionTools",
    "label": "Dimension",
    "kind": "command",
    "command": "Sketcher_CompDimensionTools",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": ("single tool=true and separated tools=false (defaults)",),
}


@rpc_method
def sketcher_comp_dimension_tools(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
