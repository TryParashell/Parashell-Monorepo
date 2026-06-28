from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

import auth_config


class AuthError(Exception):
    pass


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def generate_pkce() -> tuple[str, str]:
    verifier = _b64url(secrets.token_bytes(64))
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = _b64url(digest)
    return verifier, challenge


def generate_state() -> str:
    return _b64url(secrets.token_bytes(24))


def decode_jwt_claims(token: str) -> dict:
    if not token:
        return {}
    parts = token.split(".")
    if len(parts) < 2:
        return {}
    try:
        payload = _b64url_decode(parts[1])
        claims = json.loads(payload.decode("utf-8"))
    except (ValueError, json.JSONDecodeError, UnicodeDecodeError):
        return {}
    if not isinstance(claims, dict):
        return {}
    return claims


def _verifying_ssl_context() -> ssl.SSLContext:
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


_SUCCESS_HTML = b"Success! You may close this tab and return to Parashell"

_FAILURE_HTML = b"Uh oh! Something broke, contact support or your sales rep for help"


class _CallbackHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path != auth_config.CALLBACK_PATH:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        params = urllib.parse.parse_qs(parsed.query)
        result = {
            "code": params.get("code", [None])[0],
            "state": params.get("state", [None])[0],
            "error": params.get("error", [None])[0],
            "error_description": params.get("error_description", [None])[0],
        }
        self.server.auth_result = result
        body = (
            _SUCCESS_HTML if result["code"] and not result["error"] else _FAILURE_HTML
        )
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        return


class LoginFlow:
    def __init__(self):
        self._verifier, self._challenge = generate_pkce()
        self._state = generate_state()
        self._server = HTTPServer((auth_config.LOOPBACK_HOST, 0), _CallbackHandler)
        self._server.auth_result = None
        self._server.timeout = 0.5
        port = self._server.server_address[1]
        self._redirect_uri = "http://%s:%d%s" % (
            auth_config.LOOPBACK_HOST,
            port,
            auth_config.CALLBACK_PATH,
        )

    @property
    def redirect_uri(self) -> str:
        return self._redirect_uri

    def authorize_url(self) -> str:
        query = urllib.parse.urlencode(
            {
                "client_id": auth_config.client_id(),
                "redirect_uri": self._redirect_uri,
                "response_type": "code",
                "scope": auth_config.SCOPES,
                "state": self._state,
                "code_challenge": self._challenge,
                "code_challenge_method": "S256",
            }
        )
        return auth_config.authorize_url() + "?" + query

    def wait_for_code(self, timeout: float | None = None) -> str:
        deadline = time.monotonic() + (
            timeout if timeout is not None else auth_config.CALLBACK_TIMEOUT
        )
        result = None
        try:
            while time.monotonic() < deadline:
                if self._server.auth_result is not None:
                    break
                self._server.handle_request()
        finally:
            result = self._server.auth_result
        if result is None:
            raise AuthError("Timed out waiting for the sign-in to complete.")
        if result.get("error"):
            raise AuthError(
                result.get("error_description")
                or result.get("error")
                or "sign-in error"
            )
        if result.get("state") != self._state:
            raise AuthError("State mismatch in the authentication callback.")
        code = result.get("code")
        if not code:
            raise AuthError("No authorization code was returned.")
        return code

    def poll_for_code(self) -> str | None:
        previous_timeout = self._server.timeout
        self._server.timeout = 0
        try:
            self._server.handle_request()
        finally:
            self._server.timeout = previous_timeout
        result = self._server.auth_result
        if result is None:
            return None
        if result.get("error"):
            raise AuthError(
                result.get("error_description")
                or result.get("error")
                or "sign-in error"
            )
        if result.get("state") != self._state:
            raise AuthError("State mismatch in the authentication callback.")
        code = result.get("code")
        if not code:
            raise AuthError("No authorization code was returned.")
        return code

    def exchange(self, code: str) -> dict:
        response = _post_token(
            {
                "grant_type": "authorization_code",
                "client_id": auth_config.client_id(),
                "code": code,
                "redirect_uri": self._redirect_uri,
                "code_verifier": self._verifier,
            }
        )
        return build_session(response)

    def close(self):
        try:
            self._server.server_close()
        except Exception:
            pass


def _post_token(fields: dict) -> dict:
    data = urllib.parse.urlencode(fields).encode("utf-8")
    request = urllib.request.Request(
        auth_config.token_url(),
        data=data,
        headers={
            "User-Agent": auth_config.user_agent(),
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    context = _verifying_ssl_context()
    try:
        with urllib.request.urlopen(
            request, timeout=auth_config.HTTP_TIMEOUT, context=context
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise AuthError("Token request failed: " + _read_error(exc))
    except urllib.error.URLError as exc:
        raise AuthError("Could not reach the authentication server: %s" % exc.reason)
    if not isinstance(payload, dict) or not payload.get("access_token"):
        raise AuthError("Token response did not contain an access token.")
    return payload


def _read_error(exc) -> str:
    try:
        body = exc.read().decode("utf-8")
        document = json.loads(body)
        if isinstance(document, dict):
            return (
                document.get("error_description")
                or document.get("error")
                or document.get("message")
                or body
            )
        return body
    except Exception:
        return "HTTP %s" % getattr(exc, "code", "error")


def fetch_userinfo(access_token: str) -> dict:
    request = urllib.request.Request(
        auth_config.userinfo_url(),
        headers={
            "User-Agent": auth_config.user_agent(),
            "Accept": "application/json",
            "Authorization": "Bearer " + access_token,
        },
        method="GET",
    )
    context = _verifying_ssl_context()
    with urllib.request.urlopen(
        request, timeout=auth_config.HTTP_TIMEOUT, context=context
    ) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not isinstance(payload, dict):
        return {}
    return payload


def _user_from_claims(claims: dict) -> dict:
    return {
        "sub": claims.get("sub", ""),
        "email": claims.get("email", ""),
        "email_verified": bool(claims.get("email_verified", False)),
        "name": claims.get("name", ""),
        "given_name": claims.get("given_name", ""),
        "family_name": claims.get("family_name", ""),
        "org_id": claims.get("org_id", ""),
    }


def _expires_at(response: dict, access_token: str) -> int:
    now = int(time.time())
    expires_in = int(response.get("expires_in", 0) or 0)
    if expires_in > 0:
        return now + expires_in
    claims = decode_jwt_claims(access_token)
    exp = claims.get("exp")
    if isinstance(exp, (int, float)) and exp > 0:
        return int(exp)
    return now + auth_config.ACCESS_TOKEN_FALLBACK_TTL


def build_session(response: dict) -> dict:
    now = int(time.time())
    access_token = response.get("access_token", "")
    id_token = response.get("id_token", "") or ""
    claims = decode_jwt_claims(id_token)
    user = _user_from_claims(claims)
    if not user["email"]:
        access_claims = decode_jwt_claims(access_token)
        if access_claims.get("sub") and not user["sub"]:
            user["sub"] = access_claims["sub"]
        try:
            info = fetch_userinfo(access_token)
            merged = _user_from_claims(info)
            for key, value in merged.items():
                if value and not user.get(key):
                    user[key] = value
        except Exception:
            pass
    return {
        "version": 1,
        "authkit_domain": auth_config.authkit_domain(),
        "client_id": auth_config.client_id(),
        "access_token": access_token,
        "id_token": id_token,
        "refresh_token": response.get("refresh_token", ""),
        "token_type": response.get("token_type", "bearer"),
        "scope": response.get("scope", auth_config.SCOPES),
        "access_token_expires_at": _expires_at(response, access_token),
        "obtained_at": now,
        "user": user,
    }


def refresh_session(session: dict) -> dict:
    refresh_token = session.get("refresh_token")
    if not refresh_token:
        raise AuthError("No refresh token is available; sign in again.")
    response = _post_token(
        {
            "grant_type": "refresh_token",
            "client_id": auth_config.client_id(),
            "refresh_token": refresh_token,
        }
    )
    refreshed = build_session(response)
    if not refreshed.get("refresh_token"):
        refreshed["refresh_token"] = refresh_token
    if not refreshed["user"].get("email") and session.get("user"):
        refreshed["user"] = session["user"]
    return refreshed


class TokenStore:
    def __init__(self, path: str | None = None):
        self._path = path or auth_config.auth_file_path()
        self._lock = threading.Lock()

    @property
    def path(self) -> str:
        return self._path

    def load(self) -> dict | None:
        with self._lock:
            try:
                with open(self._path, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
            except (OSError, ValueError):
                return None
        if not isinstance(data, dict) or not data.get("refresh_token"):
            return None
        return data

    def save(self, session: dict) -> None:
        directory = os.path.dirname(self._path)
        with self._lock:
            os.makedirs(directory, exist_ok=True)
            try:
                os.chmod(directory, 0o700)
            except OSError:
                pass
            temp_path = self._path + ".tmp"
            flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
            descriptor = os.open(temp_path, flags, 0o600)
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                    json.dump(session, handle, indent=2, sort_keys=True)
                    handle.flush()
                    os.fsync(handle.fileno())
            except Exception:
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass
                raise
            os.replace(temp_path, self._path)
            try:
                os.chmod(self._path, 0o600)
            except OSError:
                pass

    def clear(self) -> None:
        with self._lock:
            try:
                os.remove(self._path)
            except FileNotFoundError:
                pass
            except OSError:
                pass


_store = TokenStore()


def store() -> TokenStore:
    return _store


def current_session() -> dict | None:
    return _store.load()


def current_user() -> dict | None:
    session = _store.load()
    if session is None:
        return None
    return session.get("user")


def is_signed_in() -> bool:
    return _store.load() is not None


def sign_out() -> None:
    _store.clear()


def valid_access_token() -> str | None:
    session = _store.load()
    if session is None:
        return None
    expires_at = int(session.get("access_token_expires_at", 0) or 0)
    now = int(time.time())
    if session.get("access_token") and (
        expires_at == 0 or now < expires_at - auth_config.ACCESS_TOKEN_LEEWAY
    ):
        return session["access_token"]
    refreshed = refresh_session(session)
    _store.save(refreshed)
    return refreshed.get("access_token") or None


def fetch_mecontrol(access_token: str) -> dict:
    request = urllib.request.Request(
        auth_config.mecontrol_url(),
        headers={
            "User-Agent": auth_config.user_agent(),
            "Accept": "application/json",
            "Authorization": "Bearer " + access_token,
        },
        method="GET",
    )
    context = _verifying_ssl_context()
    with urllib.request.urlopen(
        request, timeout=auth_config.HTTP_TIMEOUT, context=context
    ) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not isinstance(payload, dict):
        return {}
    return payload


def update_mecontrol(payload: dict) -> dict | None:
    if not isinstance(payload, dict):
        return None
    session = _store.load()
    if session is None:
        return None
    session["mecontrol"] = payload
    session["mecontrol_updated_at"] = int(time.time())
    account = payload.get("account")
    if isinstance(account, dict):
        name = account.get("name")
        user = session.get("user")
        if name and isinstance(user, dict):
            user["name"] = name
    _store.save(session)
    return session
