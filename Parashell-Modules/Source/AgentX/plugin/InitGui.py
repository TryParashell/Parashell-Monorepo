import FreeCADGui


class ToggleParashellCommand:
    def GetResources(self):
        return {
            "MenuText": "Toggle Parashell Sidebar",
            "ToolTip": "Show or hide the Parashell AI assistant sidebar",
        }

    def Activated(self):
        from parashell import panel
        panel.toggle_or_setup()

    def IsActive(self):
        return True


FreeCADGui.addCommand("Parashell_Toggle", ToggleParashellCommand())


class ParashellWorkbench(FreeCADGui.Workbench):
    MenuText = "Parashell"
    ToolTip = "AI Assistant Sidebar"
    Icon = ""

    def Initialize(self):
        self.appendToolbar("Parashell", ["Parashell_Toggle"])
        self.appendMenu("Parashell", [
            "Parashell_Toggle",
        ])

    def Activated(self):
        pass

    def Deactivated(self):
        pass

    def GetClassName(self):
        return "Gui::PythonWorkbench"


FreeCADGui.addWorkbench(ParashellWorkbench())


def _startup():
    from parashell import panel
    panel.setup_panel()


from PySide6.QtCore import QTimer

_init_timer = QTimer()
_init_timer.setSingleShot(True)
_init_timer.timeout.connect(_startup)
_init_timer.start(500)
