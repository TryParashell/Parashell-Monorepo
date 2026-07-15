from __future__ import annotations

import json
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path

CI_USER_AGENT = "PS-CI/0.0.1"
GATED_MODULE = "bridge"
TOOLS_DIR_NAME = "tools"
RPC_METHODS_DIR_NAME = "rpc_methods"

_BRIDGE_SRC = Path(__file__).resolve().parents[2] / "modules" / "src" / "bridge"
_document_cache: dict | None = None
_exclusion_cache: dict[str, bool] = {}
_included_cache: dict[str, tuple[frozenset[str], frozenset[str]]] = {}


def _load_hostcontrol():
    if str(_BRIDGE_SRC) not in sys.path:
        sys.path.insert(0, str(_BRIDGE_SRC))
    import hostcontrol

    return hostcontrol


def _verifying_ssl_context() -> ssl.SSLContext:
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _fetch_document() -> dict:
    global _document_cache
    if _document_cache is None:
        hostcontrol = _load_hostcontrol()
        request = urllib.request.Request(
            hostcontrol.HOSTCONTROL_URL,
            headers={
                "User-Agent": CI_USER_AGENT,
                "Accept": "application/json",
                hostcontrol.DEVICE_ID_HEADER: hostcontrol.device_id(),
            },
            method="GET",
        )
        with urllib.request.urlopen(
            request,
            timeout=hostcontrol.HOSTCONTROL_TIMEOUT,
            context=_verifying_ssl_context(),
        ) as response:
            status = getattr(response, "status", None)
            if status is None:
                status = response.getcode()
            if status < 200 or status >= 300:
                raise RuntimeError("HostControl returned status " + str(status))
            document = json.loads(response.read().decode("utf-8"))
        if (
            not isinstance(document, dict)
            or document.get("schema") != hostcontrol.HOSTCONTROL_SCHEMA
        ):
            raise RuntimeError("unexpected HostControl schema")
        _document_cache = document
    return _document_cache


def exclusion_active(module: str) -> bool:
    if module != GATED_MODULE:
        return False
    if module not in _exclusion_cache:
        hostcontrol = _load_hostcontrol()
        active = hostcontrol.read_bridge_only_exclude_tools(_fetch_document())
        if active:
            sys.stderr.write(
                "bridge tool gating: BRIDGE_ONLY_EXCLUDE_TOOLS is enabled; shipping "
                "only the HostControl included_tools set\n"
            )
        _exclusion_cache[module] = active
    return _exclusion_cache[module]


def _included(module: str) -> tuple[frozenset[str], frozenset[str]]:
    if module not in _included_cache:
        hostcontrol = _load_hostcontrol()
        document = _fetch_document()
        tools = hostcontrol.read_bridge_included_tools(document)
        rpc_methods = hostcontrol.read_bridge_included_rpc_methods(document)
        if not tools:
            raise RuntimeError(
                "HostControl service 'bdg' has no included_tools while "
                "BRIDGE_ONLY_EXCLUDE_TOOLS is enabled"
            )
        if not rpc_methods:
            raise RuntimeError(
                "HostControl service 'bdg' has no included_rpc_methods while "
                "BRIDGE_ONLY_EXCLUDE_TOOLS is enabled"
            )
        _included_cache[module] = (tools, rpc_methods)
    return _included_cache[module]


def is_excluded(rel_posix: str, active: bool) -> bool:
    if not active:
        return False
    parts = rel_posix.split("/")
    if len(parts) < 2:
        return False
    stem = parts[-1].split(".")[0]
    tools, rpc_methods = _included(GATED_MODULE)
    if parts[0] == TOOLS_DIR_NAME:
        return stem not in tools
    if parts[0] == RPC_METHODS_DIR_NAME:
        return stem not in rpc_methods
    return False
