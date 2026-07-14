import argparse
import base64
import json
import os
import ssl
import sys
import urllib.error
import urllib.request

DEFAULT_URL = "https://api7.parashell.cloud"
DEFAULT_LOOKING_FOR = "coordinates of part1"
DEFAULT_TEXT = (
    "Objects in document Unnamed:\n"
    + "\n".join(
        f"- Box{i} (Part::Box) Length=10 Width=20 Height=30 "
        f"Placement=[x={i} y={i * 2} z={i * 3}]"
        for i in range(1, 60)
    )
)


def _token(args) -> str:
    token = args.token or os.environ.get("OBS_TOKEN", "")
    token = token.strip()
    if token.lower().startswith("bearer "):
        token = token[len("bearer ") :].strip()
    if not token:
        sys.exit(
            "No token. Pass it as the first argument or set OBS_TOKEN. "
            "Usage: python ping_observer.py <JWT> [--looking-for '...'] [--url ...]"
        )
    return token


def _print_response(status: int, body: bytes) -> None:
    print(f"status: {status}")
    text = body.decode("utf-8", "replace")
    try:
        parsed = json.loads(text)
        print("json:")
        print(json.dumps(parsed, indent=2, ensure_ascii=False))
    except ValueError:
        print("body:")
        print(text)


def _healthz(url: str, ctx: ssl.SSLContext) -> None:
    req = urllib.request.Request(url.rstrip("/") + "/healthz", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
            print("--- healthz ---")
            _print_response(resp.status, resp.read())
    except urllib.error.HTTPError as exc:
        print("--- healthz ---")
        _print_response(exc.code, exc.read())
    except Exception as exc:
        print("--- healthz ---")
        print("failed:", repr(exc))


def main() -> None:
    parser = argparse.ArgumentParser(description="Ping the prod Observer backend.")
    parser.add_argument("token", nargs="?", help="WorkOS access token (JWT)")
    parser.add_argument("--url", default=DEFAULT_URL, help="Observer base URL")
    parser.add_argument("--looking-for", default=DEFAULT_LOOKING_FOR)
    parser.add_argument(
        "--text",
        default=None,
        help="Tool output to summarize; defaults to a large sample over the threshold",
    )
    parser.add_argument(
        "--text-file", default=None, help="Read the tool output from this file"
    )
    parser.add_argument(
        "--insecure", action="store_true", help="Skip TLS verification"
    )
    args = parser.parse_args()

    token = _token(args)
    if args.text_file:
        with open(args.text_file, "r", encoding="utf-8") as handle:
            text = handle.read()
    else:
        text = args.text if args.text is not None else DEFAULT_TEXT

    ctx = ssl.create_default_context()
    if args.insecure:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE

    _healthz(args.url, ctx)

    encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
    payload = json.dumps({"c": encoded, "l": args.looking_for}).encode("utf-8")
    print(f"\n--- POST {args.url.rstrip('/')}/ ---")
    print(f"input chars: {len(text)}  lookingFor: {args.looking_for!r}")
    req = urllib.request.Request(
        args.url.rstrip("/") + "/",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Bearer " + token,
            "User-Agent": "obs-ping/0.1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120, context=ctx) as resp:
            _print_response(resp.status, resp.read())
    except urllib.error.HTTPError as exc:
        _print_response(exc.code, exc.read())
    except Exception as exc:
        print("request failed:", repr(exc))


if __name__ == "__main__":
    main()
