# Installing Python Dependencies into FreeCAD

FreeCAD bundles its own Python interpreter, so you must install packages into that — not your system Python or conda environment.

## Find FreeCAD's Python

FreeCAD's Python executable is inside its installation directory:

| OS | Default path |
|----|-------------|
| Windows | `C:\Program Files\FreeCAD 1.1\bin\python.exe` |
| Linux | `/usr/lib/freecad/bin/python` |
| macOS | `/Applications/FreeCAD.app/Contents/Resources/bin/python` |

## Install a Package

Use FreeCAD's Python directly with pip. On Windows, open **Command Prompt as Administrator**:

```cmd
"C:\Program Files\FreeCAD 1.1\bin\python.exe" -m pip install <package-name>
```

To ensure it installs into FreeCAD's own site-packages rather than your user profile:

```cmd
"C:\Program Files\FreeCAD 1.1\bin\python.exe" -m pip install <package-name> --target "C:\Program Files\FreeCAD 1.1\lib\site-packages"
```

> **Why run as Administrator?** Without it, pip may fall back to installing into your user profile (`AppData\Roaming\Python\...`) instead of FreeCAD's directory, which may not be on FreeCAD's import path.

## Version Pins and cmd Gotcha

When installing packages with version constraints, **always quote each package spec** in cmd. The `<` and `>` characters are shell redirects and will silently break the command if unquoted:

```cmd
REM Wrong — < and > are interpreted as file redirects
"C:\Program Files\FreeCAD 1.1\bin\python.exe" -m pip install mcp>=1.9,<2.0

REM Correct
"C:\Program Files\FreeCAD 1.1\bin\python.exe" -m pip install "mcp>=1.9,<2.0"
```

To install this plugin's dependencies:

```cmd
"C:\Program Files\FreeCAD 1.1\bin\python.exe" -m pip install "mcp>=1.9,<2.0" "Pillow>=12.2,<13.0" "validators>=0.35,<1.0"
```

Or point at requirements.txt directly:

```cmd
"C:\Program Files\FreeCAD 1.1\bin\python.exe" -m pip install -r requirements.txt
```

## Verify the Install

Open FreeCAD's Python console via **View → Panels → Python Console** (open a document first if Panels is greyed out), then run:

```python
import mcp, PIL, validators; print("all good")
```

## Notes

- **Do not use your system conda** with `-p` pointing at the FreeCAD directory — FreeCAD's install is not a conda environment and this will fail.
- **AppImage builds on Linux** cannot be modified this way — extract the AppImage first or use the conda-forge version of FreeCAD instead.
- If a package isn't available via pip, try conda-forge with a conda-installed FreeCAD where the environment is a proper conda prefix.