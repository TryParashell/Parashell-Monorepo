from __future__ import annotations

import json
from typing import Any

_SAFE_ERROR_TYPES = {
    "invalid_request_error",
    "authentication_error",
    "permission_error",
    "not_found_error",
    "rate_limit_error",
    "api_error",
    "api_connection_error",
    "timeout_error",
    "service_unavailable_error",
    "bad_request_error",
    "internal_server_error",
}

_STATUS_ERROR_TYPES = {
    400: "invalid_request_error",
    401: "authentication_error",
    403: "permission_error",
    404: "not_found_error",
    408: "timeout_error",
    409: "invalid_request_error",
    413: "invalid_request_error",
    422: "invalid_request_error",
    429: "rate_limit_error",
    500: "api_error",
    502: "api_error",
    503: "service_unavailable_error",
    504: "timeout_error",
}

_STATUS_MESSAGES = {
    400: "The request was invalid.",
    401: "Authentication failed.",
    403: "You do not have access to this resource.",
    404: "The requested resource was not found.",
    408: "The upstream request timed out. Please retry.",
    409: "The request conflicts with the current state.",
    413: "The request payload is too large.",
    422: "The request could not be processed.",
    429: "Rate limit exceeded. Please retry later.",
    500: "The model provider returned an error. Please retry.",
    502: "The model provider was unreachable. Please retry.",
    503: "The service is temporarily unavailable. Please retry.",
    504: "The model provider timed out. Please retry.",
}

_DEFAULT_MESSAGE = "An unexpected error occurred while processing the request."


def _error_type_for(status_code: int, upstream_type: Any) -> str:
    if isinstance(upstream_type, str) and upstream_type in _SAFE_ERROR_TYPES:
        return upstream_type
    if status_code in _STATUS_ERROR_TYPES:
        return _STATUS_ERROR_TYPES[status_code]
    if 400 <= status_code < 500:
        return "invalid_request_error"
    return "api_error"


def _message_for(status_code: int) -> str:
    if status_code in _STATUS_MESSAGES:
        return _STATUS_MESSAGES[status_code]
    if 400 <= status_code < 500:
        return "The request could not be processed."
    if 500 <= status_code < 600:
        return "The model provider returned an error. Please retry."
    return _DEFAULT_MESSAGE


def _upstream_error_type(raw_body: bytes | str | None) -> Any:
    if raw_body is None:
        return None
    if isinstance(raw_body, bytes):
        try:
            text = raw_body.decode("utf-8")
        except UnicodeDecodeError:
            return None
    else:
        text = raw_body
    try:
        parsed = json.loads(text)
    except (ValueError, TypeError):
        return None
    if not isinstance(parsed, dict):
        return None
    error = parsed.get("error")
    if isinstance(error, dict):
        return error.get("type")
    return None


def sanitize_error_body(
    status_code: int, raw_body: bytes | str | None
) -> dict[str, Any]:
    error_type = _error_type_for(status_code, _upstream_error_type(raw_body))
    return {
        "error": {
            "message": _message_for(status_code),
            "type": error_type,
            "code": status_code,
        }
    }
