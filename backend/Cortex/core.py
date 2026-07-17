import base64
import binascii
import io
import secrets
import tokenize


class CodePayloadError(ValueError):
    pass


def strip_comments(source: str) -> str:
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return source
    comment_lines = {tok.start[0] for tok in tokens if tok.type == tokenize.COMMENT}
    rebuilt = ""
    last_lineno = -1
    last_col = 0
    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            continue
        start_line, start_col = tok.start
        end_line, end_col = tok.end
        if start_line > last_lineno:
            last_col = 0
        if tok.type in (tokenize.NEWLINE, tokenize.NL):
            rebuilt += "\n"
            last_col = 0
            last_lineno = end_line
            continue
        if start_col > last_col:
            rebuilt += " " * (start_col - last_col)
        rebuilt += tok.string
        last_col = end_col
        last_lineno = end_line
    kept = []
    for index, line in enumerate(rebuilt.split("\n"), start=1):
        if index in comment_lines and not line.strip():
            continue
        kept.append(line)
    return "\n".join(kept)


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
    tag = ""
    head = stripped
    marker = stripped.lower().find("tag:")
    if marker != -1:
        head = stripped[:marker]
        tag = stripped[marker + 4 :].strip()
    tokens = [token.strip() for token in head.split(",") if token.strip()]
    safe = bool(tokens) and tokens[0] == "0"
    parametric = True
    consumed = 1 if tokens else 0
    if len(tokens) > 1 and tokens[1] in ("8", "9"):
        parametric = tokens[1] == "8"
        consumed = 2
    if not tag:
        leftover = tokens[consumed:]
        if leftover:
            tag = ", ".join(leftover)
    result = {"s": safe, "p": parametric}
    if not safe or not parametric:
        result["t"] = tag
    return result
