import os
import sys


def _module_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _sibling_dir(*names):
    root = _module_root()
    for name in names:
        path = os.path.join(root, name)
        if os.path.isdir(path):
            return path
    try:
        entries = os.listdir(root)
    except OSError:
        return None
    wanted = {name.lower() for name in names}
    for entry in entries:
        if entry.lower() in wanted:
            path = os.path.join(root, entry)
            if os.path.isdir(path):
                return path
    return None


def _prepend_sibling(*names):
    path = _sibling_dir(*names)
    if path and path not in sys.path:
        sys.path.insert(0, path)


def _has_module(directory, module_name):
    if not directory or not os.path.isdir(directory):
        return False
    try:
        entries = os.listdir(directory)
    except OSError:
        return False
    for entry in entries:
        root, ext = os.path.splitext(entry)
        if ext in (".py", ".pyd", ".so") and root.split(".")[0] == module_name:
            return True
    return False


def _patched_resolve_bridge_dir():
    sibling = _sibling_dir("Bridge", "bridge")
    if _has_module(sibling, "bridge"):
        return sibling

    try:
        import FreeCAD
    except Exception:
        return None

    for getter in ("getUserAppDataDir", "getResourceDir", "getHomePath"):
        try:
            base = getattr(FreeCAD, getter)()
        except Exception:
            continue
        for name in ("Bridge", "bridge"):
            candidate = os.path.join(base, "Mod", name)
            if _has_module(candidate, "bridge"):
                return candidate
    return None


def _patched_resolve_auth_core():
    try:
        import auth_core

        return auth_core
    except Exception:
        pass

    sibling = _sibling_dir("Auth", "auth")
    if os.path.isdir(sibling):
        if sibling not in sys.path:
            sys.path.insert(0, sibling)
        try:
            import auth_core

            return auth_core
        except Exception:
            return None
    return None


_prepend_sibling("auth", "Auth")
_prepend_sibling("bridge", "Bridge")

import _agent_initgui

_agent_initgui._resolve_bridge_dir = _patched_resolve_bridge_dir
_agent_initgui._resolve_auth_core = _patched_resolve_auth_core
