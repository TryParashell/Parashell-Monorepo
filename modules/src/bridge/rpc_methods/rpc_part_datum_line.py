from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "part_datum_line",
    "freecad_name": "Part_DatumLine",
    "label": "Datum Line",
    "kind": "command",
    "command": "Part_DatumLine",
    "index": 0,
    "workbench_id": "PartWorkbench",
    "conditions": (),
}


@rpc_method
def part_datum_line(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
