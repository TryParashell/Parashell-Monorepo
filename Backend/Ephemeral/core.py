import base64
import binascii
import re
import uuid

_DATA_URL_RE = re.compile(
    r"^data:(?P<content_type>[^;,]*?)(?P<params>(?:;[^;,]+)*?)(?P<base64>;base64)?,(?P<data>.*)$",
    re.DOTALL,
)

_EXTENSION_BY_CONTENT_TYPE = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/gif": "gif",
    "image/webp": "webp",
    "image/bmp": "bmp",
    "image/tiff": "tiff",
    "image/svg+xml": "svg",
    "image/heic": "heic",
    "image/heif": "heif",
    "application/pdf": "pdf",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/mpeg": "mp3",
    "audio/mp4": "mp4",
    "audio/ogg": "ogg",
    "audio/webm": "weba",
    "video/mp4": "mp4",
    "video/webm": "webm",
    "text/plain": "txt",
    "application/json": "json",
    "application/octet-stream": "bin",
}

_DEFAULT_CONTENT_TYPE = "application/octet-stream"


class PayloadError(ValueError):
    pass


def _decode_base64(raw: str) -> bytes:
    stripped = "".join(raw.split())
    if not stripped:
        raise PayloadError("empty base64 payload")
    padding = len(stripped) % 4
    if padding:
        stripped += "=" * (4 - padding)
    try:
        return base64.b64decode(stripped, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise PayloadError("invalid base64 payload") from exc


def parse_payload(
    data_url: str | None,
    data: str | None,
    content_type: str | None,
) -> tuple[bytes, str]:
    if data_url is not None:
        match = _DATA_URL_RE.match(data_url.strip())
        if not match:
            raise PayloadError("malformed data URL")
        if match.group("base64") is None:
            raise PayloadError("only base64-encoded data URLs are supported")
        resolved_type = (
            match.group("content_type") or ""
        ).strip() or _DEFAULT_CONTENT_TYPE
        decoded = _decode_base64(match.group("data"))
        return decoded, resolved_type
    if data is not None:
        resolved_type = (content_type or "").strip() or _DEFAULT_CONTENT_TYPE
        decoded = _decode_base64(data)
        return decoded, resolved_type
    raise PayloadError("either data_url or data must be provided")


def extension_for(content_type: str) -> str:
    base = content_type.split(";", 1)[0].strip().lower()
    return _EXTENSION_BY_CONTENT_TYPE.get(base, "bin")


def object_name(content_type: str, prefix: str) -> str:
    extension = extension_for(content_type)
    token = uuid.uuid4().hex
    cleaned_prefix = prefix.strip("/")
    if cleaned_prefix:
        return f"{cleaned_prefix}/{token}.{extension}"
    return f"{token}.{extension}"


_USER_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")


class UserIdError(ValueError):
    pass


def sanitize_user_id(user_id: str) -> str:
    if not isinstance(user_id, str):
        raise UserIdError("user id must be a string")
    cleaned = user_id.strip()
    if not cleaned or not _USER_ID_RE.match(cleaned):
        raise UserIdError("user id contains unsupported characters")
    return cleaned


def user_object_prefix(root: str, user_id: str) -> str:
    cleaned_root = (root or "").strip("/")
    cleaned_user = sanitize_user_id(user_id)
    if cleaned_root:
        return f"{cleaned_root}/{cleaned_user}"
    return cleaned_user
