from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_split",
    "freecad_name": "Sketcher_Split",
    "label": "Split Edge",
    "kind": "command",
    "command": "Sketcher_Split",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_split(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
