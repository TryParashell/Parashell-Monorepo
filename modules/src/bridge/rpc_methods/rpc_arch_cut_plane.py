from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "arch_cut_plane",
    "freecad_name": "Arch_CutPlane",
    "label": "Cut With Plane",
    "kind": "command",
    "command": "Arch_CutPlane",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def arch_cut_plane(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
