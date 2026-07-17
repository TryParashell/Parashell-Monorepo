import base64
import re

import pytest

from core import (
    CodePayloadError,
    decode_code,
    generate_agent_token,
    strip_comments,
    verdict_response,
)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("x = 1  # inline\n", "x = 1\n"),
        ("# full line\nx = 1\n", "x = 1\n"),
        ("x = '# not comment'\n", "x = '# not comment'\n"),
        ("x = 1\n# middle\ny = 2\n", "x = 1\ny = 2\n"),
        ("def f():\n    # indented\n    return 1\n", "def f():\n    return 1\n"),
        ("x = 1 # c\ny = 2 # d\n", "x = 1\ny = 2\n"),
        ("\n# only comment\n\n", "\n\n"),
        ("x = 1\n\n# c\n\ny = 2\n", "x = 1\n\n\ny = 2\n"),
        ("'''# docstring kept'''\n", "'''# docstring kept'''\n"),
        ("x = 1 \\\n# continuation comment\n", "x = 1"),
        ("if True:\n    x = 1  # c\n", "if True:\n    x = 1\n"),
        ("items = [\n  1, # one\n  2,\n]\n", "items = [\n  1,\n  2,\n]\n"),
        ("# coding: utf-8\nx='é'\n", "x='é'\n"),
        ("print(1)\n", "print(1)\n"),
        ("x = 1 # 🐍\n", "x = 1\n"),
    ],
)
def test_strip_comments_cases(source, expected):
    assert strip_comments(source) == expected


@pytest.mark.parametrize("source", ["def broken(:\n", "x = (1\n", "    x = 1\n"])
def test_strip_comments_returns_original_for_unparseable_source(source):
    assert strip_comments(source) == source


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (base64.b64encode(b"print(1)").decode(), "print(1)"),
        (" cHJpbnQoMSk= ", "print(1)"),
        ("YQ==\n", "a"),
        ("4piD", "☃"),
        (base64.b64encode("emoji 🚀".encode()).decode(), "emoji 🚀"),
        (base64.b64encode(b"line1\nline2").decode(), "line1\nline2"),
        (base64.b64encode(b"\x00binary-ok").decode(), "\x00binary-ok"),
        (base64.b64encode(b"   spaced   ").decode(), "   spaced   "),
        (base64.b64encode("tabs\tkept".encode()).decode(), "tabs\tkept"),
        (" Zg== ", "f"),
    ],
)
def test_decode_code_valid_payloads(raw, expected):
    assert decode_code(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "not-base64",
        "!!!!",
        "abc",
        "////",
        base64.b64encode(b"\xff").decode(),
    ],
)
def test_decode_code_invalid_payloads(raw):
    with pytest.raises(CodePayloadError):
        decode_code(raw)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("0,8", {"s": True, "p": True}),
        ("0, 8", {"s": True, "p": True}),
        (" 0 , 8 ", {"s": True, "p": True}),
        ("0", {"s": True, "p": True}),
        ("0,9", {"s": True, "p": False, "t": ""}),
        (
            "0,9,tag: np_primitive_solid",
            {"s": True, "p": False, "t": "np_primitive_solid"},
        ),
        ("1,8,tag: malware", {"s": False, "p": True, "t": "malware"}),
        ("1, 8, tag:malware", {"s": False, "p": True, "t": "malware"}),
        ("1,8", {"s": False, "p": True, "t": ""}),
        (
            "1,9,tag: network;np_no_sketch",
            {"s": False, "p": False, "t": "network;np_no_sketch"},
        ),
        ("2,9,tag: suspicious", {"s": False, "p": False, "t": "suspicious"}),
        ("1", {"s": False, "p": True, "t": ""}),
        ("nope, 8, tag: bad", {"s": False, "p": True, "t": "bad"}),
        ("1,tag:", {"s": False, "p": True, "t": ""}),
        ("1, 8, tag: one, two", {"s": False, "p": True, "t": "one, two"}),
        ("1, 8, TAG: upper", {"s": False, "p": True, "t": "upper"}),
        ("1, Malware", {"s": False, "p": True, "t": "Malware"}),
        (
            "1, reason without prefix",
            {"s": False, "p": True, "t": "reason without prefix"},
        ),
        ("", {"s": False, "p": True, "t": ""}),
    ],
)
def test_verdict_response_cases(raw, expected):
    assert verdict_response(raw) == expected


def test_generate_agent_token_shape_and_uniqueness():
    tokens = {generate_agent_token() for _ in range(100)}
    assert len(tokens) == 100
    assert all(re.fullmatch(r"[0-9a-f]{16}", token) for token in tokens)
