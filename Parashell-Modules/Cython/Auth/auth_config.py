from __future__ import annotations

import os
import sys

VERSION = "0.1.0"

USER_AGENT_PREFIX = "PS-Auth/"

AUTHKIT_DOMAIN = "restful-friend-60.authkit.app"

CLIENT_ID = "client_01KW03F8TG2YHBFT5K5579CXCA"

WORKOS_API_BASE = "https://api.workos.com"

PROVIDER = "authkit"

AUTHORIZE_PATH = "/user_management/authorize"
AUTHENTICATE_PATH = "/user_management/authenticate"

LOOPBACK_HOST = "127.0.0.1"
CALLBACK_PATH = "/callback"
CALLBACK_TIMEOUT = 300.0

HTTP_TIMEOUT = 30.0

ACCESS_TOKEN_LEEWAY = 60
ACCESS_TOKEN_FALLBACK_TTL = 240

ENV_AUTHKIT_DOMAIN = "PARASHELL_AUTHKIT_DOMAIN"
ENV_CLIENT_ID = "PARASHELL_WORKOS_CLIENT_ID"
ENV_API_BASE = "PARASHELL_WORKOS_API_BASE"
ENV_CONFIG_DIR = "PARASHELL_PARA_DIR"

CONFIG_DIR_NAME = "PARA"
AUTH_FILE_NAME = "auth.json"

STATUS_OBJECT_NAME = "ParashellAuthStatusSlot"


def user_agent() -> str:
    return USER_AGENT_PREFIX + VERSION


def authkit_domain() -> str:
    value = os.environ.get(ENV_AUTHKIT_DOMAIN, "").strip()
    if value:
        return value.rstrip("/")
    return AUTHKIT_DOMAIN.rstrip("/")


def client_id() -> str:
    value = os.environ.get(ENV_CLIENT_ID, "").strip()
    if value:
        return value
    return CLIENT_ID


def _api_base() -> str:
    value = os.environ.get(ENV_API_BASE, "").strip()
    base = value if value else WORKOS_API_BASE
    if not (base.startswith("http://") or base.startswith("https://")):
        base = "https://" + base
    return base.rstrip("/")


def authorize_url() -> str:
    return _api_base() + AUTHORIZE_PATH


def authenticate_url() -> str:
    return _api_base() + AUTHENTICATE_PATH


def config_dir() -> str:
    override = os.environ.get(ENV_CONFIG_DIR, "").strip()
    if override:
        return override
    if sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    elif os.name == "nt":
        base = os.environ.get("APPDATA", "").strip()
        if not base:
            base = os.path.expanduser("~\\AppData\\Roaming")
    else:
        base = os.environ.get("XDG_CONFIG_HOME", "").strip()
        if not base:
            base = os.path.expanduser("~/.config")
    return os.path.join(base, CONFIG_DIR_NAME)


def auth_file_path() -> str:
    return os.path.join(config_dir(), AUTH_FILE_NAME)


def mask_email(email: str) -> str:
    if not email or "@" not in email:
        return _mask_segment(email or "")
    local, _, domain = email.rpartition("@")
    masked_local = _mask_segment(local)
    if "." in domain:
        name, _, tld = domain.rpartition(".")
        masked_domain = _mask_segment(name) + "." + tld
    else:
        masked_domain = _mask_segment(domain)
    return masked_local + "@" + masked_domain


def _mask_segment(segment: str) -> str:
    if not segment:
        return ""
    if len(segment) == 1:
        return segment
    return segment[0] + "*" * (len(segment) - 1)
