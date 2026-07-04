import os
import sys


_auth_core_cache = None
_auth_warning_printed = False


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


def _patched_resolve_auth_core():
    global _auth_core_cache
    if _auth_core_cache is not None:
        return _auth_core_cache

    sibling = _sibling_dir("Auth", "auth")
    if sibling and sibling not in sys.path:
        sys.path.insert(0, sibling)

    try:
        import auth_core

        _auth_core_cache = auth_core
        return auth_core
    except Exception:
        return None


def _patched_build_auth_provider():
    def provider():
        global _auth_warning_printed
        try:
            auth_core = _patched_resolve_auth_core()
            if auth_core is None:
                if not _auth_warning_printed:
                    try:
                        import FreeCAD

                        FreeCAD.Console.PrintWarning(
                            "Parashell Agent: Auth module not found yet; "
                            "waiting for a signed-in session.\n"
                        )
                    except Exception:
                        pass
                    _auth_warning_printed = True
                return None
            if not auth_core.is_signed_in():
                return None
            token = auth_core.valid_access_token()
            if not token:
                return None
            session = auth_core.current_session() or {}
            user = session.get("user") or {}
            return {
                "accessToken": token,
                "user": {
                    "sub": user.get("sub", ""),
                    "email": user.get("email", ""),
                    "name": user.get("name", ""),
                    "profilePictureUrl": user.get("profile_picture_url", ""),
                },
            }
        except Exception:
            return None

    return provider


_prepend_sibling("auth", "Auth")

import _agent_initgui

_agent_initgui._resolve_auth_core = _patched_resolve_auth_core
_agent_initgui._build_auth_provider = _patched_build_auth_provider
