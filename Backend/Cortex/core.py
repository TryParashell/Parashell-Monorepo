import base64
import binascii
import secrets


class CodePayloadError(ValueError):
    pass


def generate_agent_token() -> str:
    return secrets.token_hex(8)


def decode_code(raw: str) -> str:
    stripped = "".join(raw.split())
    if not stripped:
        raise CodePayloadError("empty code payload")
    try:
        decoded = base64.b64decode(stripped, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise CodePayloadError("invalid base64 code payload") from exc
    try:
        return decoded.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CodePayloadError("code payload is not valid utf-8") from exc


def verdict_response(raw_verdict: str) -> dict:
    if raw_verdict.strip() == "0":
        return {"s": True}
    return {"v": False}
