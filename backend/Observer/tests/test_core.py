import base64

import pytest

import re

from core import (
    MAX_INPUT_BYTES,
    MAX_MARKDOWN_CHARS,
    LookingForError,
    PayloadError,
    decode_output,
    generate_agent_token,
    markdown_response,
    truncate_markdown,
    truncate_tool_output,
    validate_looking_for,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (base64.b64encode(b"hello world").decode(), "hello world"),
        (" aGVsbG8= ", "hello"),
        ("YQ==\n", "a"),
        ("4piD", "\u2603"),
        (base64.b64encode("emoji \U0001f680".encode()).decode(), "emoji \U0001f680"),
        (base64.b64encode(b"line1\nline2").decode(), "line1\nline2"),
        (base64.b64encode(b"   spaced   ").decode(), "   spaced   "),
        (base64.b64encode("tabs\tkept".encode()).decode(), "tabs\tkept"),
    ],
)
def test_decode_output_valid_payloads(raw, expected):
    assert decode_output(raw) == expected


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
def test_decode_output_invalid_payloads(raw):
    with pytest.raises(PayloadError):
        decode_output(raw)


def test_truncate_tool_output_passes_short_text_unchanged():
    text = "a" * 4096
    assert truncate_tool_output(text) == text


def test_truncate_tool_output_truncates_and_appends_ellipsis():
    text = "a" * (MAX_INPUT_BYTES + 100)
    result = truncate_tool_output(text)
    assert result.endswith("\u2026")
    assert len(result.encode("utf-8")) == MAX_INPUT_BYTES


def test_truncate_tool_output_never_splits_a_multibyte_character():
    text = "\u2603" * MAX_INPUT_BYTES
    result = truncate_tool_output(text)
    assert result.endswith("\u2026")
    assert len(result.encode("utf-8")) <= MAX_INPUT_BYTES
    assert "\ufffd" not in result


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("find the box dimensions", "find the box dimensions"),
        ("  extra   spacing   here  ", "extra spacing here"),
        ("match sketch* constraints", "match sketch* constraints"),
        ("a b c", "a b c"),
        ("value1 value2 value3", "value1 value2 value3"),
        ("*", "*"),
        ("  *  ", "*"),
    ],
)
def test_validate_looking_for_accepts_valid_input(raw, expected):
    assert validate_looking_for(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "two words",
        "Find The Box",
        "find the box.",
        "find, the box",
        "find the box!",
        "what's the value here",
        " ".join(["word"] * 51),
    ],
)
def test_validate_looking_for_rejects_invalid_input(raw):
    with pytest.raises(LookingForError):
        validate_looking_for(raw)


def test_validate_looking_for_rejects_non_string():
    with pytest.raises(LookingForError):
        validate_looking_for(None)


def test_validate_looking_for_accepts_exact_word_bounds():
    assert validate_looking_for("one two three") == "one two three"
    fifty = " ".join(["word"] * 50)
    assert validate_looking_for(fifty) == fifty


def test_truncate_markdown_passes_short_markdown_unchanged():
    markdown = "# heading\n\nsome content"
    assert truncate_markdown(markdown) == markdown


def test_truncate_markdown_truncates_long_markdown_with_ellipsis():
    markdown = "x" * (MAX_MARKDOWN_CHARS + 500)
    result = truncate_markdown(markdown)
    assert result.endswith("...")
    assert len(result) == MAX_MARKDOWN_CHARS


def test_truncate_markdown_keeps_exact_limit():
    markdown = "y" * MAX_MARKDOWN_CHARS
    assert truncate_markdown(markdown) == markdown


def test_markdown_response_strips_and_wraps():
    assert markdown_response("  # title  ") == {"md": "# title"}


def test_markdown_response_truncates_oversized_markdown():
    result = markdown_response("z" * (MAX_MARKDOWN_CHARS + 10))
    assert result["md"].endswith("...")
    assert len(result["md"]) == MAX_MARKDOWN_CHARS


_TRUNCATION_NOTE = (
    "The output was truncated for context window safety, "
    "try being more specific in the *lookingFor* field."
)


def test_markdown_response_appends_truncation_note_when_truncated():
    result = markdown_response("here is a partial answer", truncated=True)
    assert result["md"] == "here is a partial answer\n\n" + _TRUNCATION_NOTE


def test_markdown_response_note_stands_alone_for_empty_truncated_output():
    result = markdown_response("", truncated=True)
    assert result["md"] == _TRUNCATION_NOTE


def test_markdown_response_keeps_note_and_respects_limit_when_truncated():
    result = markdown_response("z" * (MAX_MARKDOWN_CHARS + 500), truncated=True)
    assert result["md"].endswith(_TRUNCATION_NOTE)
    assert "..." in result["md"]
    assert len(result["md"]) <= MAX_MARKDOWN_CHARS


def test_generate_agent_token_shape_and_uniqueness():
    tokens = {generate_agent_token() for _ in range(100)}
    assert len(tokens) == 100
    assert all(re.fullmatch(r"[0-9a-f]{16}", token) for token in tokens)
