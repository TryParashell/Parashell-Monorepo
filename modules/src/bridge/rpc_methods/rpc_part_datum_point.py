from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_datum_point",
    "freecad_name": "Part_DatumPoint",
    "label": "Datum Point",
    "kind": "command",
    "command": "Part_DatumPoint",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_datum_point(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
