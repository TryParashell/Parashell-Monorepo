import os

import FreeCAD

os.environ.setdefault("QSG_RHI_BACKEND", "opengl")

try:
    from PySide6.QtCore import QCoreApplication, Qt

    if QCoreApplication.instance() is None:
        QCoreApplication.setAttribute(
            Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True
        )
except Exception as exc:
    FreeCAD.Console.PrintWarning(
        f"Parashell Agent: could not set AA_ShareOpenGLContexts: {exc}\n"
    )

try:
    from PySide6.QtQuick import QQuickWindow, QSGRendererInterface

    if QQuickWindow.graphicsApi() != QSGRendererInterface.GraphicsApi.OpenGL:
        QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.OpenGL)
except Exception as exc:
    FreeCAD.Console.PrintWarning(
        f"Parashell Agent: could not pin Qt Quick to OpenGL: {exc}\n"
    )

FreeCAD.Console.PrintMessage("Parashell Agent plugin loaded.\n")
