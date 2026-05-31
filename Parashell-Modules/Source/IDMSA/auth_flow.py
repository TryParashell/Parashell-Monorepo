import base64
import hashlib
import http.server
import secrets
import threading
import urllib.parse
import webbrowser

import idmsa


_SUCCESS_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Parashell - Signed In</title>
<style>
  body { font-family: -apple-system, Segoe UI, Roboto, sans-serif; background: #0f1117; color: #e6e8ee; display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; }
  .card { background: #171a23; border: 1px solid #262b38; border-radius: 12px; padding: 40px 48px; text-align: center; max-width: 420px; }
  h1 { font-size: 20px; margin: 0 0 12px; }
  p { color: #9aa3b2; font-size: 14px; line-height: 1.5; margin: 0; }
  .check { width: 56px; height: 56px; border-radius: 50%; background: rgba(80,200,120,0.15); display: flex; align-items: center; justify-content: center; margin: 0 auto 20px; }
  .check svg { width: 28px; height: 28px; }
</style>
</head>
<body>
  <div class="card">
    <div class="check">
      <svg viewBox="0 0 24 24" fill="none" stroke="#50c878" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg>
    </div>
    <h1>You're signed in</h1>
    <p>You can close this tab and return to FreeCAD.</p>
  </div>
</body>
</html>"""

_ERROR_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Parashell - Sign In Failed</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, Roboto, sans-serif; background: #0f1117; color: #e6e8ee; display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; }}
  .card {{ background: #171a23; border: 1px solid #3a2630; border-radius: 12px; padding: 40px 48px; text-align: center; max-width: 420px; }}
  h1 {{ font-size: 20px; margin: 0 0 12px; }}
  p {{ color: #9aa3b2; font-size: 14px; line-height: 1.5; margin: 0; }}
</style>
</head>
<body>
  <div class="card">
    <h1>Sign in failed</h1>
    <p>{message}</p>
  </div>
</body>
</html>"""


def _generate_pkce_pair():
    verifier_bytes = secrets.token_bytes(48)
    code_verifier = (
        base64.urlsafe_b64encode(verifier_bytes).rstrip(b"=").decode("ascii")
    )
    challenge_digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    code_challenge = (
        base64.urlsafe_b64encode(challenge_digest).rstrip(b"=").decode("ascii")
    )
    return code_verifier, code_challenge


class _CallbackResult:
    def __init__(self):
        self.code = None
        self.state = None
        self.error = None
        self.event = threading.Event()


def _make_handler(result, expected_state):
    class _Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args, **kwargs):
            pass

        def _respond(self, status, html):
            body = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/callback":
                self._respond(404, _ERROR_HTML.format(message="Unknown callback path."))
                return

            params = urllib.parse.parse_qs(parsed.query)
            returned_state = params.get("state", [None])[0]
            error = params.get("error", [None])[0]
            error_description = params.get("error_description", [None])[0]
            code = params.get("code", [None])[0]

            if returned_state != expected_state:
                result.error = (
                    "State mismatch. The sign-in response could not be verified."
                )
                self._respond(400, _ERROR_HTML.format(message=result.error))
                result.event.set()
                return

            if error:
                result.error = error_description or error
                self._respond(400, _ERROR_HTML.format(message=result.error))
                result.event.set()
                return

            if not code:
                result.error = "No authorization code was returned."
                self._respond(400, _ERROR_HTML.format(message=result.error))
                result.event.set()
                return

            result.code = code
            result.state = returned_state
            self._respond(200, _SUCCESS_HTML)
            result.event.set()

    return _Handler


def run_login_flow(timeout=300):
    code_verifier, code_challenge = _generate_pkce_pair()
    state = secrets.token_urlsafe(24)

    result = _CallbackResult()
    handler = _make_handler(result, state)

    server = http.server.HTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    redirect_uri = f"http://127.0.0.1:{port}/callback"

    server_thread = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True
    )
    server_thread.start()

    query = urllib.parse.urlencode(
        {
            "url": redirect_uri,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "state": state,
        }
    )
    consent_url = f"{idmsa.authenticator_url()}?{query}"

    opened = webbrowser.open(consent_url, new=2)
    if not opened:
        server.shutdown()
        server.server_close()
        raise idmsa.AccountError(
            "Could not open a web browser. Open this URL manually to sign in:\n"
            + consent_url
        )

    completed = result.event.wait(timeout=timeout)
    server.shutdown()
    server_thread.join(timeout=5)
    server.server_close()

    if not completed:
        raise idmsa.AccountError("Sign in timed out. Please try again.")

    if result.error:
        raise idmsa.AccountError(result.error)

    if not result.code:
        raise idmsa.AccountError("Sign in did not complete.")

    token = idmsa.exchange_code_for_token(result.code, code_verifier, redirect_uri)
    account = idmsa.fetch_account(token)

    return token, account
