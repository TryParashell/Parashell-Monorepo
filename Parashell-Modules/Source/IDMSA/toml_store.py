import os
import tempfile

try:
    import tomllib as _toml_reader
except ModuleNotFoundError:
    _toml_reader = None


def _decode_basic_string(raw):
    out = []
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == "\\":
            i += 1
            if i >= n:
                raise ValueError("Invalid escape at end of string")
            esc = raw[i]
            if esc == "n":
                out.append("\n")
            elif esc == "t":
                out.append("\t")
            elif esc == "r":
                out.append("\r")
            elif esc == '"':
                out.append('"')
            elif esc == "\\":
                out.append("\\")
            elif esc == "b":
                out.append("\b")
            elif esc == "f":
                out.append("\f")
            elif esc == "u":
                hex_digits = raw[i + 1 : i + 5]
                if len(hex_digits) != 4:
                    raise ValueError("Invalid \\u escape")
                out.append(chr(int(hex_digits, 16)))
                i += 4
            elif esc == "U":
                hex_digits = raw[i + 1 : i + 9]
                if len(hex_digits) != 8:
                    raise ValueError("Invalid \\U escape")
                out.append(chr(int(hex_digits, 16)))
                i += 8
            else:
                raise ValueError(f"Unknown escape sequence \\{esc}")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def _parse_value(token):
    token = token.strip()
    if not token:
        raise ValueError("Empty value")
    if token[0] == '"':
        if len(token) < 2 or token[-1] != '"':
            raise ValueError("Unterminated string value")
        return _decode_basic_string(token[1:-1])
    if token[0] == "'":
        if len(token) < 2 or token[-1] != "'":
            raise ValueError("Unterminated literal string value")
        return token[1:-1]
    if token == "true":
        return True
    if token == "false":
        return False
    try:
        if any(c in token for c in (".", "e", "E")) and token.lower() not in (
            "nan",
            "inf",
        ):
            return float(token)
        return int(token)
    except ValueError:
        return token


def _fallback_loads(text):
    result = {}
    current = result
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            current = result
            for part in section.split("."):
                key = part.strip()
                current = current.setdefault(key, {})
            continue
        if "=" not in line:
            continue
        key_part, value_part = line.split("=", 1)
        key = key_part.strip()
        if key.startswith('"') and key.endswith('"') and len(key) >= 2:
            key = _decode_basic_string(key[1:-1])
        comment_idx = _find_comment(value_part)
        if comment_idx is not None:
            value_part = value_part[:comment_idx]
        current[key] = _parse_value(value_part)
    return result


def _find_comment(value_part):
    in_string = False
    quote_char = ""
    for idx, ch in enumerate(value_part):
        if in_string:
            if ch == quote_char and (quote_char == "'" or value_part[idx - 1] != "\\"):
                in_string = False
        else:
            if ch in ('"', "'"):
                in_string = True
                quote_char = ch
            elif ch == "#":
                return idx
    return None


def loads(text):
    if _toml_reader is not None:
        return _toml_reader.loads(text)
    return _fallback_loads(text)


def load_file(path):
    if not os.path.isfile(path):
        return {}
    with open(path, "r", encoding="utf-8") as handle:
        return loads(handle.read())


def _escape_basic_string(value):
    out = ['"']
    for ch in value:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\b":
            out.append("\\b")
        elif ch == "\f":
            out.append("\\f")
        elif ord(ch) < 0x20:
            out.append("\\u%04X" % ord(ch))
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _format_value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return _escape_basic_string(value)
    raise TypeError(f"Unsupported TOML value type: {type(value).__name__}")


def dumps(data):
    root_lines = []
    table_blocks = []

    for key, value in data.items():
        if isinstance(value, dict):
            table_blocks.append((key, value))
        else:
            root_lines.append(f"{key} = {_format_value(value)}")

    chunks = []
    if root_lines:
        chunks.append("\n".join(root_lines))

    for table_name, table_value in table_blocks:
        block_lines = [f"[{table_name}]"]
        for key, value in table_value.items():
            if isinstance(value, dict):
                raise ValueError(
                    "Nested tables deeper than one level are not supported"
                )
            block_lines.append(f"{key} = {_format_value(value)}")
        chunks.append("\n".join(block_lines))

    return "\n\n".join(chunks) + "\n"


def save_file(path, data):
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)

    fd, tmp_path = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(dumps(data))
            handle.flush()
            os.fsync(handle.fileno())
        if os.path.exists(path):
            os.replace(tmp_path, path)
        else:
            os.rename(tmp_path, path)
        _restrict_permissions(path)
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def _restrict_permissions(path):
    if os.name == "posix":
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
