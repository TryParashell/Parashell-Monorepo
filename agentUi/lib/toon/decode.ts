export interface ToonDecodeOptions {
  indent?: number;
}

export type ToonValue =
  null | boolean | number | string | ToonValue[] | { [key: string]: ToonValue };

type Entry = { depth: number; raw: string };

type Header = {
  key: string;
  length: number;
  delimiter: string;
  fields: string[] | null;
  rest: string;
};

const KEY_CHAR_RE = /[A-Za-z0-9_.]/;
const NUMERIC_RE = /^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?$/;

function findClosingQuote(text: string, openIndex: number): number {
  let index = openIndex + 1;
  while (index < text.length) {
    const char = text[index];
    if (char === "\\") {
      index += 2;
      continue;
    }
    if (char === '"') {
      return index;
    }
    index += 1;
  }
  return -1;
}

function findMatchingBrace(text: string, openIndex: number): number {
  let index = openIndex + 1;
  let inQuotes = false;
  while (index < text.length) {
    const char = text[index];
    if (inQuotes) {
      if (char === "\\") {
        index += 2;
        continue;
      }
      if (char === '"') {
        inQuotes = false;
      }
      index += 1;
      continue;
    }
    if (char === '"') {
      inQuotes = true;
      index += 1;
      continue;
    }
    if (char === "}") {
      return index;
    }
    index += 1;
  }
  return -1;
}

function firstUnquotedChar(text: string, target: string): number {
  let inQuotes = false;
  let index = 0;
  while (index < text.length) {
    const char = text[index];
    if (inQuotes) {
      if (char === "\\") {
        index += 2;
        continue;
      }
      if (char === '"') {
        inQuotes = false;
      }
      index += 1;
      continue;
    }
    if (char === '"') {
      inQuotes = true;
      index += 1;
      continue;
    }
    if (char === target) {
      return index;
    }
    index += 1;
  }
  return -1;
}

function splitDelimited(text: string, delimiter: string): string[] {
  const out: string[] = [];
  let current = "";
  let inQuotes = false;
  let index = 0;
  while (index < text.length) {
    const char = text[index];
    if (inQuotes) {
      if (char === "\\") {
        current += char + (text[index + 1] ?? "");
        index += 2;
        continue;
      }
      if (char === '"') {
        inQuotes = false;
      }
      current += char;
      index += 1;
      continue;
    }
    if (char === '"') {
      inQuotes = true;
      current += char;
      index += 1;
      continue;
    }
    if (char === delimiter) {
      out.push(current);
      current = "";
      index += 1;
      continue;
    }
    current += char;
    index += 1;
  }
  out.push(current);
  return out;
}

function unescapeString(inner: string): string {
  let out = "";
  let index = 0;
  while (index < inner.length) {
    const char = inner[index];
    if (char === "\\") {
      const next = inner[index + 1];
      if (next === "\\") out += "\\";
      else if (next === '"') out += '"';
      else if (next === "n") out += "\n";
      else if (next === "r") out += "\r";
      else if (next === "t") out += "\t";
      else if (next === "u") {
        const hex = inner.slice(index + 2, index + 6);
        out += String.fromCharCode(parseInt(hex, 16));
        index += 6;
        continue;
      } else out += next ?? "";
      index += 2;
      continue;
    }
    out += char;
    index += 1;
  }
  return out;
}

function decodeKeyToken(token: string): string {
  const trimmed = token.trim();
  if (
    trimmed.length >= 2 &&
    trimmed.startsWith('"') &&
    findClosingQuote(trimmed, 0) === trimmed.length - 1
  ) {
    return unescapeString(trimmed.slice(1, -1));
  }
  return trimmed;
}

function decodePrimitive(token: string): ToonValue {
  const value = token.trim();
  if (value === "") return "";
  if (value[0] === '"') {
    const end = findClosingQuote(value, 0);
    if (end === value.length - 1) {
      return unescapeString(value.slice(1, end));
    }
    return value;
  }
  if (value === "true") return true;
  if (value === "false") return false;
  if (value === "null") return null;
  if (NUMERIC_RE.test(value)) {
    const parsed = Number(value);
    if (Number.isFinite(parsed)) {
      return Object.is(parsed, -0) ? 0 : parsed;
    }
  }
  return value;
}

function parseHeader(raw: string): Header | null {
  let index = 0;
  let key = "";
  if (raw[0] === '"') {
    const end = findClosingQuote(raw, 0);
    if (end < 0) return null;
    key = unescapeString(raw.slice(1, end));
    index = end + 1;
  } else {
    while (index < raw.length && KEY_CHAR_RE.test(raw[index])) {
      index += 1;
    }
    key = raw.slice(0, index);
  }

  if (raw[index] !== "[") return null;
  index += 1;

  let digits = "";
  while (index < raw.length && raw[index] >= "0" && raw[index] <= "9") {
    digits += raw[index];
    index += 1;
  }
  if (digits === "") return null;
  if (digits.length > 1 && digits[0] === "0") return null;

  let delimiter = ",";
  if (raw[index] === "\t") {
    delimiter = "\t";
    index += 1;
  } else if (raw[index] === "|") {
    delimiter = "|";
    index += 1;
  }

  if (raw[index] !== "]") return null;
  index += 1;

  let fields: string[] | null = null;
  if (raw[index] === "{") {
    const close = findMatchingBrace(raw, index);
    if (close < 0) return null;
    const inner = raw.slice(index + 1, close);
    fields = splitDelimited(inner, delimiter).map(decodeKeyToken);
    index = close + 1;
  }

  if (raw[index] !== ":") return null;
  index += 1;

  return {
    key,
    length: parseInt(digits, 10),
    delimiter,
    fields,
    rest: raw.slice(index),
  };
}

function isListMarker(raw: string): boolean {
  return raw === "-" || raw.startsWith("- ");
}

function isRowLine(raw: string, delimiter: string): boolean {
  const colon = firstUnquotedChar(raw, ":");
  const delim = firstUnquotedChar(raw, delimiter);
  if (colon < 0) return true;
  if (delim < 0) return false;
  return delim < colon;
}

class ToonReader {
  private readonly entries: Entry[];
  private pos = 0;

  constructor(entries: Entry[]) {
    this.entries = entries;
  }

  private parseTabularRows(header: Header, rowDepth: number): ToonValue[] {
    const fields = header.fields ?? [];
    const rows: ToonValue[] = [];
    while (this.pos < this.entries.length) {
      const entry = this.entries[this.pos];
      if (entry.depth !== rowDepth) break;
      if (isListMarker(entry.raw)) break;
      if (!isRowLine(entry.raw, header.delimiter)) break;
      const cells = splitDelimited(entry.raw, header.delimiter).map(
        decodePrimitive,
      );
      const object: { [key: string]: ToonValue } = {};
      for (let i = 0; i < fields.length; i += 1) {
        object[fields[i]] = i < cells.length ? cells[i] : "";
      }
      rows.push(object);
      this.pos += 1;
    }
    return rows;
  }

  private parseHeaderedArray(header: Header, headerDepth: number): ToonValue[] {
    if (header.fields !== null) {
      return this.parseTabularRows(header, headerDepth + 1);
    }
    if (header.rest.trim() !== "") {
      return splitDelimited(header.rest, header.delimiter).map(decodePrimitive);
    }
    if (header.length === 0) {
      return [];
    }
    return this.parseListItems(headerDepth + 1);
  }

  private parseListItems(itemDepth: number): ToonValue[] {
    const items: ToonValue[] = [];
    while (this.pos < this.entries.length) {
      const entry = this.entries[this.pos];
      if (entry.depth !== itemDepth || !isListMarker(entry.raw)) break;
      items.push(this.parseListItem(itemDepth));
    }
    return items;
  }

  private parseListItem(itemDepth: number): ToonValue {
    const entry = this.entries[this.pos];
    const raw = entry.raw;
    if (raw === "-") {
      this.pos += 1;
      return {};
    }
    const content = raw.slice(2);
    const header = parseHeader(content);
    if (header && header.key === "") {
      this.pos += 1;
      return this.parseHeaderedArray(header, itemDepth);
    }
    if (header && header.key !== "") {
      this.entries[this.pos] = { depth: itemDepth + 1, raw: content };
      return this.parseObject(itemDepth + 1);
    }
    if (firstUnquotedChar(content, ":") >= 0) {
      this.entries[this.pos] = { depth: itemDepth + 1, raw: content };
      return this.parseObject(itemDepth + 1);
    }
    this.pos += 1;
    return decodePrimitive(content);
  }

  parseObject(depth: number): { [key: string]: ToonValue } {
    const object: { [key: string]: ToonValue } = {};
    while (this.pos < this.entries.length) {
      const entry = this.entries[this.pos];
      if (entry.depth !== depth) break;
      const raw = entry.raw;
      if (isListMarker(raw)) break;

      const header = parseHeader(raw);
      if (header && header.key !== "") {
        this.pos += 1;
        object[header.key] = this.parseHeaderedArray(header, depth);
        continue;
      }

      const colon = firstUnquotedChar(raw, ":");
      if (colon < 0) break;

      const key = decodeKeyToken(raw.slice(0, colon));
      const rest = raw.slice(colon + 1).trim();
      this.pos += 1;

      if (rest === "") {
        if (
          this.pos < this.entries.length &&
          this.entries[this.pos].depth > depth &&
          !isListMarker(this.entries[this.pos].raw)
        ) {
          object[key] = this.parseObject(depth + 1);
        } else {
          object[key] = {};
        }
      } else if (rest === "[]") {
        object[key] = [];
      } else {
        object[key] = decodePrimitive(rest);
      }
    }
    return object;
  }

  parseRootArray(header: Header): ToonValue[] {
    this.pos = 1;
    return this.parseHeaderedArray(header, 0);
  }
}

function toEntries(text: string, indent: number): Entry[] {
  const entries: Entry[] = [];
  for (const rawLine of text.split("\n")) {
    const line = rawLine.endsWith("\r") ? rawLine.slice(0, -1) : rawLine;
    const trimmedRight = line.replace(/ +$/, "");
    if (trimmedRight.trim() === "") continue;
    let leading = 0;
    while (leading < trimmedRight.length && trimmedRight[leading] === " ") {
      leading += 1;
    }
    entries.push({
      depth: Math.floor(leading / indent),
      raw: trimmedRight.slice(leading),
    });
  }
  return entries;
}

export function decodeToon(
  text: string,
  options: ToonDecodeOptions = {},
): ToonValue {
  const indent = options.indent ?? 2;
  const entries = toEntries(text, indent);
  if (entries.length === 0) {
    return {};
  }

  const first = entries[0];
  if (entries.length === 1 && first.raw === "[]") {
    return [];
  }

  const reader = new ToonReader(entries);
  const header = parseHeader(first.raw);

  if (header && header.key === "" && first.depth === 0) {
    return reader.parseRootArray(header);
  }

  if (entries.length === 1 && !(header && header.key !== "")) {
    if (firstUnquotedChar(first.raw, ":") < 0) {
      return decodePrimitive(first.raw);
    }
  }

  return reader.parseObject(0);
}
