import { describe, it } from "node:test";
import assert from "node:assert/strict";

import {
  collapseEmbeddedJson,
  compactJsonValue,
  minifyJsonText,
  stripJsonFence,
} from "../../lib/mcp/minify-json";

type Envelope = {
  __aui_modelContent: Array<{ type: "text"; text: string }>;
  value: {
    content: Array<{ type: "text"; text: string }>;
    isError: boolean;
  };
};

function envelope(text: string): Envelope {
  return {
    __aui_modelContent: [{ type: "text", text }],
    value: { content: [{ type: "text", text }], isError: false },
  };
}

describe("minifyJsonText edge cases", () => {
  it("collapses double-encoded backslash hell", () => {
    const inner = {
      document: "Twisted_Hex_Vase",
      saved: true,
      path: "C:\\Users\\odin\\Twisted_Hex_Vase.FCStd",
    };
    const message = {
      __aui_modelContent: [{ type: "text", text: JSON.stringify(inner) }],
      value: {
        content: [{ type: "text", text: JSON.stringify(inner) }],
        isError: false,
      },
    };
    const raw = JSON.stringify(message);

    const out = minifyJsonText(raw);
    const decoded = JSON.parse(out);

    assert.deepEqual(decoded.__aui_modelContent[0].text, inner);
    assert.deepEqual(decoded.value.content[0].text, inner);
    assert.equal(decoded.value.isError, false);
    assert.ok(!out.includes("\\\\\\\\"));
    assert.ok(out.length < raw.length);
  });

  it("collapses nested fenced pretty-printed JSON", () => {
    const transaction = {
      transaction: {
        id: "dawn-sleepy-witty-rocket",
        status: "applied",
        plan: {
          add: Array.from({ length: 7 }, (_, i) => ({
            name: `OuterProfile0${i}`,
            type: "Sketcher::SketchObject",
          })),
          change: [],
          destroy: [],
        },
      },
    };
    const fenced = "```json\n" + JSON.stringify(transaction, null, 2) + "\n```";
    const raw = JSON.stringify(envelope(fenced));

    const out = minifyJsonText(raw);
    const decoded = JSON.parse(out);

    assert.deepEqual(decoded.__aui_modelContent[0].text, transaction);
    assert.deepEqual(decoded.value.content[0].text, transaction);
    assert.ok(!out.includes("```"));
    assert.ok(!out.includes("\n"));
  });

  it("strips top-level fences and minifies", () => {
    const payload = { a: 1, b: ["x", "y"], c: { d: true } };
    const pretty = JSON.stringify(payload, null, 2);
    const variants = [
      "```json\n" + pretty + "\n```",
      "```\n" + pretty + "\n```",
      "```JSON\r\n" + pretty + "\r\n```",
      "   ```json\n" + pretty + "\n```   ",
    ];
    for (const wrapped of variants) {
      const out = minifyJsonText(wrapped);
      assert.deepEqual(JSON.parse(out), payload);
      assert.ok(!out.includes("```"));
      assert.ok(!out.includes("\n"));
    }
  });

  it("passes non-json and malformed text through unchanged", () => {
    const passthrough = [
      "just some prose, not json at all",
      "",
      "   ",
      '"a bare json string"',
      "42",
      "{not valid json",
      "```json\n{broken\n```",
      '```json\n{"a":1}',
      'text with ``` backticks but no real fence {"a":1}',
      "```python\nprint('hello')\n```",
    ];
    for (const text of passthrough) {
      assert.equal(minifyJsonText(text), text);
    }
  });

  it("preserves scalar-like string values", () => {
    const out = minifyJsonText('{"x":"123","y":"true","z":"null","w":"12.5"}');
    const decoded = JSON.parse(out);
    assert.deepEqual(decoded, {
      x: "123",
      y: "true",
      z: "null",
      w: "12.5",
    });
    assert.ok(Object.values(decoded).every((v) => typeof v === "string"));
  });

  it("is idempotent on pathological input", () => {
    const inner = { path: "C:\\a\\b", n: 3 };
    const raw = JSON.stringify({ text: JSON.stringify(inner), flag: false });
    const once = minifyJsonText(raw);
    const twice = minifyJsonText(once);
    assert.equal(once, twice);
    assert.deepEqual(JSON.parse(once).text, inner);
  });

  it("collapses deeply nested multi-encoding", () => {
    const core = { leaf: "value", list: [1, 2, 3] };
    const layer1 = { inner: JSON.stringify(core) };
    const layer2 = { middle: JSON.stringify(layer1) };
    const raw = JSON.stringify({ outer: JSON.stringify(layer2) });
    assert.deepEqual(JSON.parse(minifyJsonText(raw)), {
      outer: { middle: { inner: core } },
    });
  });
});

describe("stripJsonFence", () => {
  const cases: Array<[string, string]> = [
    ['```json\n{"a":1}\n```', '{"a":1}'],
    ["```JSON\n[1,2]\n```", "[1,2]"],
    ['```\n{"a":1}\n```', '{"a":1}'],
    ['```json5\n{"a":1}\n```', '{"a":1}'],
    ["```ts\nconst x = 1\n```", "const x = 1"],
    ['```json\r\n{"a":1}\r\n```', '{"a":1}'],
    ['```json{"a":1}```', '{"a":1}'],
    ['  ```json\n{"a":1}\n```  ', '{"a":1}'],
    ['not fenced {"a":1}', 'not fenced {"a":1}'],
    ['```json\n{"a":1}', '```json\n{"a":1}'],
    ['{"a":1}', '{"a":1}'],
  ];
  for (const [text, expected] of cases) {
    it(`strips ${JSON.stringify(text)}`, () => {
      assert.equal(stripJsonFence(text), expected);
    });
  }

  it("has no catastrophic backtracking", () => {
    const pathological = "```json\n" + " ".repeat(40000) + "a".repeat(40000);
    const start = performance.now();
    const result = stripJsonFence(pathological);
    const elapsed = performance.now() - start;
    assert.ok(elapsed < 1000);
    assert.equal(result, pathological.trim());
  });
});

const HORRID_ALPHABET = "abcABC012 \t\n\r\\\"'{}[]:,/.-áé漢字\u0001\u001f";

function mulberry32(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state |= 0;
    state = (state + 0x6d2b79f5) | 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function randInt(rng: () => number, min: number, max: number): number {
  return min + Math.floor(rng() * (max - min + 1));
}

function horridString(rng: () => number): string {
  let body = "";
  const length = randInt(rng, 0, 14);
  for (let i = 0; i < length; i += 1) {
    body += HORRID_ALPHABET.charAt(randInt(rng, 0, HORRID_ALPHABET.length - 1));
  }
  return "s" + body;
}

function genClean(rng: () => number, depth: number): unknown {
  const kinds =
    depth <= 0
      ? ["str", "int", "bool", "none"]
      : ["str", "int", "bool", "none", "list", "dict"];
  const kind = kinds[randInt(rng, 0, kinds.length - 1)];
  if (kind === "str") return horridString(rng);
  if (kind === "int") return randInt(rng, -100000, 100000);
  if (kind === "bool") return rng() < 0.5;
  if (kind === "none") return null;
  if (kind === "list") {
    return Array.from({ length: randInt(rng, 0, 4) }, () =>
      genClean(rng, depth - 1),
    );
  }
  const obj: Record<string, unknown> = {};
  const size = randInt(rng, 0, 4);
  for (let i = 0; i < size; i += 1) obj[`k${i}`] = genClean(rng, depth - 1);
  return obj;
}

function pollute(rng: () => number, clean: unknown, top = false): unknown {
  let node: unknown;
  if (Array.isArray(clean)) {
    node = clean.map((value) => pollute(rng, value));
  } else if (clean !== null && typeof clean === "object") {
    const obj: Record<string, unknown> = {};
    for (const [key, value] of Object.entries(
      clean as Record<string, unknown>,
    )) {
      obj[key] = pollute(rng, value);
    }
    node = obj;
  } else {
    return clean;
  }
  if (!top && rng() < 0.5) return JSON.stringify(node);
  return node;
}

function maybeFence(rng: () => number, text: string): string {
  const roll = rng();
  if (roll < 0.25) return "```json\n" + text + "\n```";
  if (roll < 0.4) return "```\n" + text + "\n```";
  if (roll < 0.5) return "```JSON\r\n" + text + "\r\n```";
  return text;
}

describe("minifyJsonText fuzz", () => {
  it("round-trips generated horrid json", () => {
    for (let seed = 0; seed < 400; seed += 1) {
      const rng = mulberry32(seed + 1);
      const clean =
        rng() < 0.5
          ? (() => {
              const obj: Record<string, unknown> = {};
              const size = randInt(rng, 0, 4);
              for (let i = 0; i < size; i += 1) obj[`k${i}`] = genClean(rng, 3);
              return obj;
            })()
          : Array.from({ length: randInt(rng, 0, 4) }, () => genClean(rng, 3));
      const polluted = pollute(rng, clean, true);
      const indent = [0, 2, 4][randInt(rng, 0, 2)];
      const raw = maybeFence(
        rng,
        JSON.stringify(polluted, null, indent || undefined),
      );

      const out = minifyJsonText(raw);
      assert.deepEqual(
        JSON.parse(out),
        clean,
        `seed ${seed} failed to collapse`,
      );
      assert.equal(minifyJsonText(out), out, `seed ${seed} not idempotent`);
    }
  });
});

const PROSE_CASES = [
  "No open documents. Create or open a document before inspecting world state.",
  "The 'lookingFor' field must be lowercase words with no punctuation, or '*'. Rewrite it and try again.",
  "Document 'Twisted_Hex_Vase' created successfully",
  'The provided output does not contain specific native FreeCAD loft property names or direct Python usage examples for lofting. It mentions "PartDesign AdditiveLoft SubtractiveLoft" as keywords and refers to "Python API" and "modeling stubs" in the Parashell documentation, suggesting that lofting functionality is available through the Python API, but details on property names and usage are not present in this excerpt.',
];

describe("minifyJsonText prose envelopes", () => {
  for (const prose of PROSE_CASES) {
    it(`preserves prose: ${prose.slice(0, 32)}`, () => {
      const raw = JSON.stringify(envelope(prose));
      const out = minifyJsonText(raw);
      const decoded = JSON.parse(out);
      assert.equal(decoded.__aui_modelContent[0].text, prose);
      assert.equal(decoded.value.content[0].text, prose);
      assert.equal(decoded.value.isError, false);
      assert.ok(!out.includes("\n"));
      assert.equal(minifyJsonText(out), out);
      assert.ok(out.length <= raw.length);
    });
  }
});

describe("collapseEmbeddedJson", () => {
  it("collapses an embedded json array string", () => {
    assert.deepEqual(collapseEmbeddedJson({ items: "[1,2,3]" }), {
      items: [1, 2, 3],
    });
  });

  it("leaves plain values untouched", () => {
    assert.deepEqual(collapseEmbeddedJson({ a: "hello", b: 3, c: null }), {
      a: "hello",
      b: 3,
      c: null,
    });
  });
});

describe("compactJsonValue", () => {
  it("stringifies optimized json without reparsing text", () => {
    const value = {
      text: JSON.stringify({ b: [1, 2], c: { d: true } }, null, 2),
    };
    const out = compactJsonValue(value);
    assert.equal(out, '{"text":{"b":[1,2],"c":{"d":true}}}');
  });

  it("keeps scalar strings as json strings", () => {
    assert.equal(compactJsonValue("{not valid json"), '"{not valid json"');
  });
});
