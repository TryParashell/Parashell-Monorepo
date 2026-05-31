import FreeCAD
import FreeCADGui

try:
    from PySide6 import QtCore
except Exception:
    QtCore = None
    FreeCAD.Console.PrintError("Parashell IDMSA: Cannot import PySide6\n")


_identity_controller = None
_status_controller = None


def _boot_identity():
    global _identity_controller, _status_controller

    try:
        from account_controller import AccountController
        from status_widget import IdentityStatusController
    except Exception as exc:
        import traceback

        FreeCAD.Console.PrintError(
            f"Parashell IDMSA: Failed to import modules: {exc}\n"
        )
        FreeCAD.Console.PrintError(traceback.format_exc() + "\n")
        return

    try:
        main_window = FreeCADGui.getMainWindow()
        if main_window is None:
            QtCore.QTimer.singleShot(1000, _boot_identity)
            return

        _identity_controller = AccountController()
        _status_controller = IdentityStatusController(_identity_controller)
        _status_controller.attach()

        if _identity_controller.is_logged_in():
            _identity_controller.refresh_account()

        FreeCAD.Console.PrintMessage("Parashell IDMSA: Identity indicator ready.\n")
    except Exception as exc:
        import traceback

        FreeCAD.Console.PrintError(f"Parashell IDMSA: Boot failed: {exc}\n")
        FreeCAD.Console.PrintError(traceback.format_exc() + "\n")


if QtCore is not None:
    QtCore.QTimer.singleShot(1200, _boot_identity)
