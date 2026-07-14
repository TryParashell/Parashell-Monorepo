from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "spreadsheet_align_right",
    "freecad_name": "Spreadsheet_AlignRight",
    "label": "Align Right",
    "kind": "command",
    "command": "Spreadsheet_AlignRight",
    "index": 0,
    "workbench_id": "SpreadsheetWorkbench",
    "conditions": (),
}


@rpc_method
def spreadsheet_align_right(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
