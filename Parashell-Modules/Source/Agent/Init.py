import os

import FreeCAD

os.environ["QT_QUICK_BACKEND"] = "software"

_chromium_flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "").split()
for _flag in (
    "--disable-gpu",
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
    "--disable-backgrounding-occluded-windows",
):
    if _flag not in _chromium_flags:
        _chromium_flags.append(_flag)
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = " ".join(_chromium_flags).strip()

try:
    from PySide6.QtQuick import QQuickWindow, QSGRendererInterface

    if QQuickWindow.graphicsApi() != QSGRendererInterface.GraphicsApi.Software:
        QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.Software)
except Exception as exc:
    FreeCAD.Console.PrintWarning(
        f"Parashell Agent: could not pin Qt Quick to software rendering: {exc}\n"
    )

FreeCAD.Console.PrintMessage("Parashell Agent plugin loaded.\n")
