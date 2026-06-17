import os

import FreeCAD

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

FreeCAD.Console.PrintMessage("Parashell Agent plugin loaded.\n")
