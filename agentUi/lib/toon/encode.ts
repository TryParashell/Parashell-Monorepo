export type ToonDelimiter = "," | "\t" | "|";

export interface ToonEncodeOptions {
  indent?: number;
  delimiter?: ToonDelimiter;
}

type JsonPrimitive = null | boolean | number | string;

const UNQUOTED_KEY_RE = /^[A-Za-z_][A-Za-z0-9_.]*$/;
const NUMERIC_LIKE_RE = /^-?\d+(?:\.\d+)?(?:e[+-]?\d+)?$/i;
const LEADING_TRAILING_WS_RE = /^\s|\s$/;
const RESERVED_CHARS_RE = /[:"\\[\]{}]/;
const CONTROL_CHARS_RE = /[\u0000-\u001f]/;

function isPrimitive(value: unknown): value is JsonPrimitive {
  return (
    value === null ||
    typeof value === "string" ||
    typeof value === "number" ||
    typeof value === "boolean"
  );
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function formatNumber(value: number): string {
  if (!Number.isFinite(value)) {
    return "null";
  }
  if (Object.is(value, -0)) {
    return "0";
  }
  return String(value);
}

function escapeString(value: string): string {
  let out = '"';
  for (const char of value) {
    if (char === "\\") {
      out += "\\\\";
    } else if (char === '"') {
      out += '\\"';
    } else if (char === "\n") {
      out += "\\n";
    } else if (char === "\r") {
      out += "\\r";
    } else if (char === "\t") {
      out += "\\t";
    } else {
      const code = char.codePointAt(0) ?? 0;
      if (code < 0x20) {
        out += "\\u" + code.toString(16).padStart(4, "0");
      } else {
        out += char;
      }
    }
  }
  return out + '"';
}

function stringNeedsQuote(value: string, delimiter: string): boolean {
  if (value.length === 0) return true;
  if (LEADING_TRAILING_WS_RE.test(value)) return true;
  if (value === "true" || value === "false" || value === "null") return true;
  if (NUMERIC_LIKE_RE.test(value)) return true;
  if (RESERVED_CHARS_RE.test(value)) return true;
  if (CONTROL_CHARS_RE.test(value)) return true;
  if (value.includes(delimiter)) return true;
  if (value === "-" || value.startsWith("-")) return true;
  return false;
}

function formatPrimitive(value: JsonPrimitive, delimiter: string): string {
  if (value === null) return "null";
  if (typeof value === "boolean") return value ? "true" : "false";
  if (typeof value === "number") return formatNumber(value);
  return stringNeedsQuote(value, delimiter) ? escapeString(value) : value;
}

function encodeKey(key: string): string {
  return UNQUOTED_KEY_RE.test(key) ? key : escapeString(key);
}

function tabularFields(values: unknown[]): string[] | null {
  if (values.length === 0) return null;
  if (!values.every(isPlainObject)) return null;
  const first = values[0] as Record<string, unknown>;
  const keys = Object.keys(first);
  if (keys.length === 0) return null;
  const keySet = new Set(keys);
  for (const entry of values as Record<string, unknown>[]) {
    const entryKeys = Object.keys(entry);
    if (entryKeys.length !== keys.length) return null;
    for (const key of entryKeys) {
      if (!keySet.has(key)) return null;
    }
    for (const key of keys) {
      if (!isPrimitive(entry[key])) return null;
    }
  }
  return keys;
}

class ToonWriter {
  private readonly lines: string[] = [];
  private readonly indent: number;
  private readonly delimiter: string;
  private readonly delimiterSymbol: string;

  constructor(options: ToonEncodeOptions) {
    this.indent = options.indent ?? 2;
    this.delimiter = options.delimiter ?? ",";
    this.delimiterSymbol = this.delimiter === "," ? "" : this.delimiter;
  }

  private pad(depth: number): string {
    return " ".repeat(this.indent * depth);
  }

  private cells(values: JsonPrimitive[]): string {
    return values
      .map((value) => formatPrimitive(value, this.delimiter))
      .join(this.delimiter);
  }

  private emitArray(prefix: string, values: unknown[], depth: number): void {
    const head = this.pad(depth) + prefix;
    if (values.length === 0) {
      this.lines.push(prefix === "" ? this.pad(depth) + "[]" : head + ": []");
      return;
    }

    const bracket = `[${values.length}${this.delimiterSymbol}]`;

    if (values.every(isPrimitive)) {
      this.lines.push(
        `${head}${bracket}: ${this.cells(values as JsonPrimitive[])}`,
      );
      return;
    }

    const fields = tabularFields(values);
    if (fields) {
      const header = fields.map(encodeKey).join(this.delimiter);
      this.lines.push(`${head}${bracket}{${header}}:`);
      for (const entry of values as Record<string, JsonPrimitive>[]) {
        const row = fields.map((field) => entry[field]);
        this.lines.push(this.pad(depth + 1) + this.cells(row));
      }
      return;
    }

    this.lines.push(`${head}${bracket}:`);
    for (const value of values) {
      this.emitListItem(value, depth + 1);
    }
  }

  private emitListItem(value: unknown, depth: number): void {
    const marker = this.pad(depth) + "- ";

    if (Array.isArray(value)) {
      const bracket = `[${value.length}${this.delimiterSymbol}]`;
      if (value.length === 0) {
        this.lines.push(`${this.pad(depth)}- ${bracket}:`);
        return;
      }
      if (value.every(isPrimitive)) {
        this.lines.push(`${marker}${bracket}: ${this.cells(value)}`);
        return;
      }
      this.lines.push(`${marker}${bracket}:`);
      for (const inner of value) {
        this.emitListItem(inner, depth + 1);
      }
      return;
    }

    if (isPlainObject(value)) {
      this.emitObjectListItem(value, depth);
      return;
    }

    this.lines.push(
      marker + formatPrimitive(value as JsonPrimitive, this.delimiter),
    );
  }

  private emitObjectListItem(
    value: Record<string, unknown>,
    depth: number,
  ): void {
    const entries = Object.entries(value);
    if (entries.length === 0) {
      this.lines.push(this.pad(depth) + "-");
      return;
    }

    const firstWriter = new ToonWriter({
      indent: this.indent,
      delimiter: this.delimiter as ToonDelimiter,
    });
    firstWriter.emitField(entries[0][0], entries[0][1], depth + 1);
    const firstBlock = firstWriter.lines;
    const childPad = this.pad(depth + 1);
    firstBlock[0] =
      this.pad(depth) + "- " + firstBlock[0].slice(childPad.length);
    for (const line of firstBlock) {
      this.lines.push(line);
    }

    for (let index = 1; index < entries.length; index += 1) {
      this.emitField(entries[index][0], entries[index][1], depth + 1);
    }
  }

  private emitField(key: string, value: unknown, depth: number): void {
    const keyToken = encodeKey(key);

    if (Array.isArray(value)) {
      this.emitArray(keyToken, value, depth);
      return;
    }

    if (isPlainObject(value)) {
      this.lines.push(`${this.pad(depth)}${keyToken}:`);
      if (Object.keys(value).length > 0) {
        this.emitObjectFields(value, depth + 1);
      }
      return;
    }

    this.lines.push(
      `${this.pad(depth)}${keyToken}: ${formatPrimitive(value as JsonPrimitive, this.delimiter)}`,
    );
  }

  private emitObjectFields(
    value: Record<string, unknown>,
    depth: number,
  ): void {
    for (const [key, entry] of Object.entries(value)) {
      this.emitField(key, entry, depth);
    }
  }

  encode(value: unknown): string {
    if (Array.isArray(value)) {
      this.emitArray("", value, 0);
    } else if (isPlainObject(value)) {
      if (Object.keys(value).length === 0) {
        return "";
      }
      this.emitObjectFields(value, 0);
    } else {
      this.lines.push(formatPrimitive(value as JsonPrimitive, this.delimiter));
    }
    return this.lines.join("\n");
  }
}

export function encodeToon(
  value: unknown,
  options: ToonEncodeOptions = {},
): string {
  return new ToonWriter(options).encode(value);
}
