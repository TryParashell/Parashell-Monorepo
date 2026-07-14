from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "spreadsheet_style_underline",
    "freecad_name": "Spreadsheet_StyleUnderline",
    "label": "Underline Text",
    "kind": "command",
    "command": "Spreadsheet_StyleUnderline",
    "index": 0,
    "workbench_id": "SpreadsheetWorkbench",
    "conditions": (),
}


@rpc_method
def spreadsheet_style_underline(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
