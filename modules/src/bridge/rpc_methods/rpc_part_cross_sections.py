from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_cross_sections",
    "freecad_name": "Part_CrossSections",
    "label": "Cross-Sections",
    "kind": "command",
    "command": "Part_CrossSections",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_cross_sections(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
