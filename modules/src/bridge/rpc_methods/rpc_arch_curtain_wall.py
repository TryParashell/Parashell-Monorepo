from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "arch_curtain_wall",
    "freecad_name": "Arch_CurtainWall",
    "label": "Curtain Wall",
    "kind": "command",
    "command": "Arch_CurtainWall",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def arch_curtain_wall(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
