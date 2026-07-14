from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "arch_rebar",
    "freecad_name": "Arch_Rebar",
    "label": "Custom Rebar",
    "kind": "command",
    "command": "Arch_Rebar",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": ("Reinforcement/RebarTools addon not imported",),
}


@rpc_method
def arch_rebar(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
