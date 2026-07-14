from __future__ import annotations

from rpc import (
    Any,
    FreeCAD,
    FreeCADGui,
    _list_to_color,
    rpc_request_queue,
    rpc_response_queue,
)


def _get_command(operation: dict[str, Any]):
    command_name = operation["command"]
    command = FreeCADGui.Command.get(command_name)
    workbench_id = operation.get("workbench_id")
    if command is None and workbench_id:
        workbenches = FreeCADGui.listWorkbenches()
        if workbench_id in workbenches:
            FreeCADGui.activateWorkbench(workbench_id)
            command = FreeCADGui.Command.get(command_name)
    if command is not None:
        FreeCADGui.Command.update()
    return command


def _run_command_operation(operation: dict[str, Any]) -> dict[str, Any]:
    command_name = operation["command"]
    command = _get_command(operation)
    if command is None:
        conditions = operation.get("conditions", ())
        availability = (
            f" Conditional availability: {'; '.join(conditions)}." if conditions else ""
        )
        return {
            "success": False,
            "error": (
                f"FreeCAD command '{command_name}' is unavailable in this build or "
                f"its workbench is not installed.{availability}"
            ),
        }
    if not command.isActive():
        return {
            "success": False,
            "error": (
                f"FreeCAD command '{command_name}' is inactive in the current document, "
                "selection, or edit state"
            ),
        }
    command.run(int(operation["index"]))
    return {
        "success": True,
        "tool_name": operation["tool_name"],
        "freecad_name": operation["freecad_name"],
        "label": operation["label"],
        "kind": operation["kind"],
        "command": command_name,
        "index": int(operation["index"]),
    }


def _run_color_operation(
    operation: dict[str, Any], color: list[float] | None, clear: bool
) -> dict[str, Any]:
    view = FreeCADGui.activeView()
    if view is None or not all(
        hasattr(view, attribute)
        for attribute in ("getSheet", "selectedRanges", "currentIndex")
    ):
        return {
            "success": False,
            "error": "Activate a spreadsheet view before using a spreadsheet color tool",
        }
    sheet = view.getSheet()
    ranges = list(view.selectedRanges())
    if not ranges:
        current = str(view.currentIndex())
        if current:
            ranges = [current]
    if not ranges:
        return {
            "success": False,
            "error": "Select at least one spreadsheet cell before setting its color",
        }
    if not clear and color is None:
        return {
            "success": False,
            "error": "Provide color channels or set clear to true",
        }
    value = None if clear else _list_to_color(color)
    channel = operation["channel"]
    setter = sheet.setForeground if channel == "foreground" else sheet.setBackground
    clearer = (
        sheet.clearForeground if channel == "foreground" else sheet.clearBackground
    )
    document = sheet.getDocument()
    document.openTransaction(operation["label"])
    try:
        for span in ranges:
            if clear:
                clearer(span)
            else:
                setter(span, value)
        document.recompute()
        document.commitTransaction()
    except Exception:
        document.abortTransaction()
        raise
    return {
        "success": True,
        "tool_name": operation["tool_name"],
        "freecad_name": operation["freecad_name"],
        "label": operation["label"],
        "kind": operation["kind"],
        "channel": channel,
        "clear": bool(clear),
        "color": list(value) if value is not None else None,
        "ranges": ranges,
        "affected": len(ranges),
    }


def run_toolbar_rpc(
    client: object,
    operation: dict[str, Any],
    color: list[float] | None = None,
    clear: bool = False,
) -> dict[str, Any]:
    def task():
        try:
            if operation["kind"] == "color_widget":
                return _run_color_operation(operation, color, clear)
            return _run_command_operation(operation)
        except Exception as exc:
            FreeCAD.Console.PrintError(
                f"{operation['tool_name']} toolbar operation failed: {exc}\n"
            )
            return {"success": False, "error": str(exc)}

    rpc_request_queue.put(task)
    return rpc_response_queue.get(timeout=client.TIMEOUT)
