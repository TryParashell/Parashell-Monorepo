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
    stripped = raw_verdict.strip()
    parts = stripped.split(",", 1)
    flag = parts[0].strip()
    if flag == "0":
        return {"s": True}
    tag = ""
    if len(parts) > 1:
        remainder = parts[1].strip()
        if remainder.lower().startswith("tag:"):
            tag = remainder[4:].strip()
        else:
            tag = remainder
    return {"s": False, "t": tag}
