import os
import sys

import FreeCAD

if sys.platform == "win32":
    _rhi_backend = "d3d11"
elif sys.platform == "darwin":
    _rhi_backend = "metal"
else:
    _rhi_backend = "opengl"

os.environ.pop("QT_QUICK_BACKEND", None)
os.environ["QSG_RHI_BACKEND"] = _rhi_backend

_chromium_flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "").split()
if "--disable-gpu" in _chromium_flags:
    _chromium_flags.remove("--disable-gpu")
for _flag in (
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
    "--disable-backgrounding-occluded-windows",
):
    if _flag not in _chromium_flags:
        _chromium_flags.append(_flag)
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = " ".join(_chromium_flags).strip()

try:
    from PySide6.QtQuick import QQuickWindow, QSGRendererInterface

    if sys.platform == "win32":
        _graphics_api = QSGRendererInterface.GraphicsApi.Direct3D11
    elif sys.platform == "darwin":
        _graphics_api = QSGRendererInterface.GraphicsApi.Metal
    else:
        _graphics_api = QSGRendererInterface.GraphicsApi.OpenGL

    if QQuickWindow.graphicsApi() != _graphics_api:
        QQuickWindow.setGraphicsApi(_graphics_api)
except Exception as exc:
    FreeCAD.Console.PrintWarning(
        f"Parashell Agent: could not pin Qt Quick graphics API: {exc}\n"
    )

FreeCAD.Console.PrintMessage("Parashell Agent plugin loaded.\n")
