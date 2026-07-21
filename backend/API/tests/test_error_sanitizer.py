from __future__ import annotations

import json

import pytest

from error_sanitizer import sanitize_error_body

_LEAKY_BODY = json.dumps(
    {
        "error": {
            "message": (
                "litellm.APIConnectionError: OpenrouterException - Response "
                "payload is not completed: <TransferEncodingError: 400>\n"
                'Traceback (most recent call last):\n  File "/app/litellm.py", '
                "line 42, in acompletion\n    raise exc"
            ),
            "type": "APIConnectionError",
            "code": "500",
        }
    }
).encode("utf-8")


@pytest.mark.parametrize(
    "leak",
    [
        "OpenrouterException",
        "TransferEncodingError",
        "Traceback",
        "/app/litellm.py",
        "acompletion",
    ],
)
def test_sanitized_body_contains_no_upstream_internal_detail(leak):
    sanitized = sanitize_error_body(500, _LEAKY_BODY)
    assert leak not in json.dumps(sanitized)


def test_sanitized_body_preserves_status_code_and_uses_safe_type():
    sanitized = sanitize_error_body(500, _LEAKY_BODY)
    assert sanitized["error"]["code"] == 500
    assert sanitized["error"]["type"] == "api_error"
    assert sanitized["error"]["message"] == (
        "The model provider returned an error. Please retry."
    )


@pytest.mark.parametrize(
    "status_code,expected_type",
    [
        (400, "invalid_request_error"),
        (401, "authentication_error"),
        (403, "permission_error"),
        (404, "not_found_error"),
        (429, "rate_limit_error"),
        (502, "api_error"),
        (503, "service_unavailable_error"),
        (504, "timeout_error"),
    ],
)
def test_status_codes_map_to_safe_error_types(status_code, expected_type):
    sanitized = sanitize_error_body(status_code, b"")
    assert sanitized["error"]["type"] == expected_type
    assert sanitized["error"]["code"] == status_code


def test_safe_upstream_type_is_preserved():
    body = json.dumps({"error": {"type": "rate_limit_error"}}).encode("utf-8")
    sanitized = sanitize_error_body(429, body)
    assert sanitized["error"]["type"] == "rate_limit_error"


def test_unsafe_upstream_type_falls_back_to_status_type():
    body = json.dumps({"error": {"type": "SomeVendorInternalError"}}).encode("utf-8")
    sanitized = sanitize_error_body(400, body)
    assert sanitized["error"]["type"] == "invalid_request_error"


@pytest.mark.parametrize("raw", [None, b"", b"not json", "plain string", b"\xff\xfe"])
def test_non_json_bodies_still_yield_clean_error(raw):
    sanitized = sanitize_error_body(500, raw)
    assert sanitized["error"]["type"] == "api_error"
    assert sanitized["error"]["code"] == 500
    assert "message" in sanitized["error"]


@pytest.mark.parametrize(
    "status_code,expected_type",
    [(418, "invalid_request_error"), (599, "api_error")],
)
def test_unmapped_status_codes_get_class_based_fallback(status_code, expected_type):
    sanitized = sanitize_error_body(status_code, b"")
    assert sanitized["error"]["type"] == expected_type
