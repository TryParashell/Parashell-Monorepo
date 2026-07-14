from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_switch_virtual_space",
    "freecad_name": "Sketcher_SwitchVirtualSpace",
    "label": "Switch Virtual Space",
    "kind": "command",
    "command": "Sketcher_SwitchVirtualSpace",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_switch_virtual_space(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
