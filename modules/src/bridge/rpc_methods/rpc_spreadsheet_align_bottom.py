from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "spreadsheet_align_bottom",
    "freecad_name": "Spreadsheet_AlignBottom",
    "label": "Align Bottom",
    "kind": "command",
    "command": "Spreadsheet_AlignBottom",
    "index": 0,
    "workbench_id": "SpreadsheetWorkbench",
    "conditions": (),
}


@rpc_method
def spreadsheet_align_bottom(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
