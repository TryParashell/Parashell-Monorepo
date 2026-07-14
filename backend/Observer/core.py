import base64
import binascii
import re
import secrets


class PayloadError(ValueError):
    pass


class LookingForError(ValueError):
    pass


MAX_INPUT_BYTES = 128 * 1024
_INPUT_ELLIPSIS = "\u2026"
_INPUT_ELLIPSIS_BYTES = len(_INPUT_ELLIPSIS.encode("utf-8"))
_INPUT_CONTENT_BUDGET = MAX_INPUT_BYTES - _INPUT_ELLIPSIS_BYTES

MAX_MARKDOWN_CHARS = 3069
_MARKDOWN_ELLIPSIS = "..."
_TRUNCATION_NOTE = (
    "The output was truncated for context window safety, "
    "try being more specific in the *lookingFor* field."
)
_TRUNCATION_SUFFIX = "\n\n" + _TRUNCATION_NOTE
_LOOKING_FOR_WILDCARD = "*"
_LOOKING_FOR_MIN_WORDS = 3
_LOOKING_FOR_MAX_WORDS = 50
_LOOKING_FOR_ALLOWED = re.compile(r"[a-z0-9 *]+")


def generate_agent_token() -> str:
    return secrets.token_hex(8)


def decode_output(raw: str) -> str:
    stripped = "".join(raw.split())
    if not stripped:
        raise PayloadError("empty output payload")
    try:
        decoded = base64.b64decode(stripped, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise PayloadError("invalid base64 output payload") from exc
    try:
        return decoded.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PayloadError("output payload is not valid utf-8") from exc


def truncate_tool_output(text: str) -> str:
    encoded = text.encode("utf-8")
    if len(encoded) <= _INPUT_CONTENT_BUDGET:
        return text
    clipped = encoded[:_INPUT_CONTENT_BUDGET].decode("utf-8", "ignore")
    return clipped + _INPUT_ELLIPSIS


def validate_looking_for(raw: str) -> str:
    if not isinstance(raw, str):
        raise LookingForError("lookingFor is required")
    collapsed = " ".join(raw.split())
    if not collapsed:
        raise LookingForError("lookingFor is required")
    if collapsed == _LOOKING_FOR_WILDCARD:
        return collapsed
    if not _LOOKING_FOR_ALLOWED.fullmatch(collapsed):
        raise LookingForError(
            "lookingFor must be lowercase words with no punctuation "
            "(an asterisk wildcard is allowed)"
        )
    word_count = len(collapsed.split())
    if word_count < _LOOKING_FOR_MIN_WORDS or word_count > _LOOKING_FOR_MAX_WORDS:
        raise LookingForError(
            "lookingFor must be between "
            + str(_LOOKING_FOR_MIN_WORDS)
            + " and "
            + str(_LOOKING_FOR_MAX_WORDS)
            + " words"
        )
    return collapsed


def truncate_markdown(markdown: str) -> str:
    if len(markdown) <= MAX_MARKDOWN_CHARS:
        return markdown
    keep = MAX_MARKDOWN_CHARS - len(_MARKDOWN_ELLIPSIS)
    return markdown[:keep] + _MARKDOWN_ELLIPSIS


def markdown_response(raw_markdown: str, truncated: bool = False) -> dict:
    body = raw_markdown.strip()
    if not truncated:
        return {"md": truncate_markdown(body)}
    budget = MAX_MARKDOWN_CHARS - len(_TRUNCATION_SUFFIX)
    if budget <= 0:
        return {"md": _TRUNCATION_NOTE[:MAX_MARKDOWN_CHARS]}
    if len(body) > budget:
        keep = budget - len(_MARKDOWN_ELLIPSIS)
        body = body[:keep] + _MARKDOWN_ELLIPSIS
    return {"md": (body + _TRUNCATION_SUFFIX).strip()}
