from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_comp_slot",
    "freecad_name": "Sketcher_CompSlot",
    "label": "Slot",
    "kind": "command",
    "command": "Sketcher_CompSlot",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_comp_slot(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
