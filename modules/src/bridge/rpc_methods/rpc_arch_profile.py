from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "arch_profile",
    "freecad_name": "Arch_Profile",
    "label": "Profile",
    "kind": "command",
    "command": "Arch_Profile",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def arch_profile(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
