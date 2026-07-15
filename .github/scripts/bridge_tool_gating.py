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

BRIDGE_ONLY_TOOL_ALLOWLIST = frozenset(
    {
        "execute_code",
        "report_issue",
        "suggest_feature",
        "gather_context",
        "get_article",
        "web_search",
        "web_fetch",
        "transaction_apply",
        "transaction_cancel",
        "transaction_create",
        "transaction_delete",
        "transaction_get",
        "transaction_list",
        "transaction_plan",
        "rollback_to_transaction",
    }
)

BRIDGE_ONLY_RPC_METHOD_ALLOWLIST = frozenset(
    {
        "rpc_execute_code",
        "rpc_request_code_approval",
        "rpc_autosave",
        "rpc_get_active_screenshot",
        "rpc_ping",
        "rpc_transaction_apply",
        "rpc_transaction_cancel",
        "rpc_transaction_create",
        "rpc_transaction_delete",
        "rpc_transaction_get",
        "rpc_transaction_list",
        "rpc_transaction_plan",
        "rpc_rollback_to_transaction",
    }
)

_BRIDGE_SRC = Path(__file__).resolve().parents[2] / "modules" / "src" / "bridge"
_exclusion_cache: dict[str, bool] = {}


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


def _fetch_exclude_flag() -> bool:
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
    return hostcontrol.read_bridge_only_exclude_tools(document)


def exclusion_active(module: str) -> bool:
    if module != GATED_MODULE:
        return False
    if module not in _exclusion_cache:
        active = _fetch_exclude_flag()
        if active:
            sys.stderr.write(
                "bridge tool gating: BRIDGE_ONLY_EXCLUDE_TOOLS is enabled; shipping "
                "only the allowlisted bridge tools\n"
            )
        _exclusion_cache[module] = active
    return _exclusion_cache[module]


def is_excluded(rel_posix: str, active: bool) -> bool:
    if not active:
        return False
    parts = rel_posix.split("/")
    if len(parts) < 2:
        return False
    stem = parts[-1].split(".")[0]
    if parts[0] == TOOLS_DIR_NAME:
        return stem not in BRIDGE_ONLY_TOOL_ALLOWLIST
    if parts[0] == RPC_METHODS_DIR_NAME:
        return stem not in BRIDGE_ONLY_RPC_METHOD_ALLOWLIST
    return False
