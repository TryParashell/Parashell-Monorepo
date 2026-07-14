from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "arch_rebar_tools",
    "freecad_name": "Arch_RebarTools",
    "label": "Reinforcement Tools",
    "kind": "command",
    "command": "Arch_RebarTools",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": ("external Reinforcement/RebarTools addon imports successfully",),
}


@rpc_method
def arch_rebar_tools(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
