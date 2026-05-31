import json
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

import toml_store


PRODUCTION_HOST = "dash.parashell.cloud"


def _env_base_url():
    override = os.environ.get("PARASHELL_DASH_URL", "").strip()
    if override:
        return override.rstrip("/")
    return f"https://{PRODUCTION_HOST}"


def base_url():
    return _env_base_url()


def authenticator_url():
    return f"{base_url()}/authenticator/callback"


def token_url():
    return f"{base_url()}/api/authenticator/token"


def account_url():
    return f"{base_url()}/api/account"


def plugin_dir():
    return os.path.dirname(os.path.abspath(__file__))


def secret_dir():
    return os.path.join(plugin_dir(), "secret")


def token_path():
    return os.path.join(secret_dir(), "tkn.toml")


class AccountError(Exception):
    def __init__(self, message, status=None, expired=False):
        super().__init__(message)
        self.status = status
        self.expired = expired


class IdentityStore:
    def __init__(self):
        self._cache = None

    def load(self):
        if self._cache is not None:
            return self._cache
        data = toml_store.load_file(token_path())
        identity = data.get("identity") if isinstance(data, dict) else None
        if not isinstance(identity, dict):
            identity = {}
        self._cache = {
            "token": str(identity.get("token", "") or ""),
            "email": str(identity.get("email", "") or ""),
            "name": str(identity.get("name", "") or ""),
            "user_id": str(identity.get("user_id", "") or ""),
            "profile_picture_url": str(identity.get("profile_picture_url", "") or ""),
            "saved_at": int(identity.get("saved_at", 0) or 0),
        }
        return self._cache

    def is_logged_in(self):
        return bool(self.load().get("token"))

    def display_name(self):
        identity = self.load()
        name = identity.get("name", "").strip()
        if name:
            return name
        email = identity.get("email", "").strip()
        if email:
            return email
        return ""

    def save(self, token, name, email, user_id, profile_picture_url):
        payload = {
            "identity": {
                "token": token,
                "name": name or "",
                "email": email or "",
                "user_id": user_id or "",
                "profile_picture_url": profile_picture_url or "",
                "saved_at": int(time.time()),
            }
        }
        toml_store.save_file(token_path(), payload)
        self._cache = None
        self.load()

    def clear(self):
        path = token_path()
        if os.path.isfile(path):
            os.remove(path)
        self._cache = None

    def token(self):
        return self.load().get("token", "")


def _build_ssl_context():
    return ssl.create_default_context()


def _http_json(url, method="GET", headers=None, data=None, timeout=30):
    request_headers = {
        "Accept": "application/json",
        "User-Agent": "Parashell-IDMSA/1.0",
    }
    if headers:
        request_headers.update(headers)

    body = None
    if data is not None:
        if isinstance(data, (bytes, bytearray)):
            body = bytes(data)
        else:
            body = urllib.parse.urlencode(data).encode("utf-8")
            request_headers.setdefault(
                "Content-Type", "application/x-www-form-urlencoded"
            )

    req = urllib.request.Request(url, data=body, headers=request_headers, method=method)

    context = _build_ssl_context() if url.lower().startswith("https") else None

    try:
        with urllib.request.urlopen(req, timeout=timeout, context=context) as resp:
            raw = resp.read().decode("utf-8")
            status = resp.getcode()
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        status = exc.code
    except urllib.error.URLError as exc:
        raise AccountError(f"Network error: {exc.reason}")
    except Exception as exc:
        raise AccountError(f"Request failed: {exc}")

    try:
        parsed = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        parsed = {}

    return status, parsed


def exchange_code_for_token(code, code_verifier, redirect_uri):
    status, parsed = _http_json(
        token_url(),
        method="POST",
        data={
            "grant_type": "authorization_code",
            "code": code,
            "code_verifier": code_verifier,
            "redirect_uri": redirect_uri,
        },
    )

    if status != 200:
        description = (
            parsed.get("error_description")
            or parsed.get("error")
            or "Token exchange failed"
        )
        raise AccountError(description, status=status)

    access_token = parsed.get("access_token")
    if not access_token or not isinstance(access_token, str):
        raise AccountError(
            "Token endpoint did not return an access token", status=status
        )

    return access_token


def fetch_account(token):
    if not token:
        raise AccountError("Not signed in", status=401)

    status, parsed = _http_json(
        account_url(),
        method="GET",
        headers={"Authorization": f"Bearer {token}"},
    )

    if status == 401:
        description = parsed.get("error_description") or "Session expired"
        raise AccountError(description, status=status, expired=True)

    if status != 200:
        description = (
            parsed.get("error_description")
            or parsed.get("error")
            or "Failed to load account"
        )
        raise AccountError(description, status=status)

    if not isinstance(parsed, dict) or "user" not in parsed:
        raise AccountError("Unexpected account response", status=status)

    return parsed
