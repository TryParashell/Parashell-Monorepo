import { describe, it } from "node:test";
import assert from "node:assert/strict";

import { encodeToon } from "../../lib/toon/encode";
import { decodeToon } from "../../lib/toon/decode";
import { tcutsToon, tcutsToonPayload } from "../../lib/mcp/tcuts-toon";

describe("encodeToon spec examples", () => {
  it("encodes flat objects", () => {
    assert.equal(
      encodeToon({ id: 123, name: "Ada", active: true }),
      "id: 123\nname: Ada\nactive: true",
    );
  });

  it("encodes nested objects", () => {
    assert.equal(
      encodeToon({ user: { id: 123, name: "Ada" } }),
      "user:\n  id: 123\n  name: Ada",
    );
  });

  it("encodes primitive arrays inline", () => {
    assert.equal(
      encodeToon({ tags: ["admin", "ops", "dev"] }),
      "tags[3]: admin,ops,dev",
    );
  });

  it("encodes tabular arrays of uniform objects", () => {
    const value = {
      items: [
        { sku: "A1", qty: 2, price: 9.99 },
        { sku: "B2", qty: 1, price: 14.5 },
      ],
    };
    assert.equal(
      encodeToon(value),
      "items[2]{sku,qty,price}:\n  A1,2,9.99\n  B2,1,14.5",
    );
  });

  it("encodes arrays of arrays as expanded list", () => {
    assert.equal(
      encodeToon({
        pairs: [
          [1, 2],
          [3, 4],
        ],
      }),
      "pairs[2]:\n  - [2]: 1,2\n  - [2]: 3,4",
    );
  });

  it("encodes mixed arrays as expanded list", () => {
    assert.equal(
      encodeToon({ items: [1, { a: 1 }, "text"] }),
      "items[3]:\n  - 1\n  - a: 1\n  - text",
    );
  });

  it("encodes objects as list items with first field on hyphen line", () => {
    const value = {
      items: [
        { id: 1, name: "First" },
        { id: 2, name: "Second", extra: true },
      ],
    };
    assert.equal(
      encodeToon(value),
      "items[2]:\n  - id: 1\n    name: First\n  - id: 2\n    name: Second\n    extra: true",
    );
  });

  it("encodes nested tabular inside a list item", () => {
    const value = {
      items: [
        {
          users: [
            { id: 1, name: "Ada" },
            { id: 2, name: "Bob" },
          ],
          status: "active",
        },
      ],
    };
    assert.equal(
      encodeToon(value),
      "items[1]:\n  - users[2]{id,name}:\n      1,Ada\n      2,Bob\n    status: active",
    );
  });

  it("quotes strings that require quoting", () => {
    assert.equal(encodeToon({ a: "" }), 'a: ""');
    assert.equal(encodeToon({ a: "true" }), 'a: "true"');
    assert.equal(encodeToon({ a: "123" }), 'a: "123"');
    assert.equal(encodeToon({ a: "-x" }), 'a: "-x"');
    assert.equal(encodeToon({ a: "a:b" }), 'a: "a:b"');
    assert.equal(encodeToon({ a: " lead" }), 'a: " lead"');
  });

  it("quotes keys that require quoting", () => {
    assert.equal(encodeToon({ "my-key": [1, 2, 3] }), '"my-key"[3]: 1,2,3');
  });

  it("emits empty containers", () => {
    assert.equal(encodeToon({}), "");
    assert.equal(encodeToon([]), "[]");
    assert.equal(encodeToon({ tags: [] }), "tags: []");
    assert.equal(encodeToon({ nested: {} }), "nested:");
  });

  it("normalizes numbers and non-finite values", () => {
    assert.equal(encodeToon({ n: -0 }), "n: 0");
    assert.equal(encodeToon({ n: 1.5 }), "n: 1.5");
    assert.equal(encodeToon({ n: Number.NaN }), "n: null");
    assert.equal(encodeToon({ n: Infinity }), "n: null");
  });
});

describe("decodeToon spec examples", () => {
  it("decodes objects", () => {
    assert.deepEqual(decodeToon("id: 123\nname: Ada\nactive: true"), {
      id: 123,
      name: "Ada",
      active: true,
    });
  });

  it("decodes tabular arrays", () => {
    assert.deepEqual(
      decodeToon("items[2]{sku,qty,price}:\n  A1,2,9.99\n  B2,1,14.5"),
      {
        items: [
          { sku: "A1", qty: 2, price: 9.99 },
          { sku: "B2", qty: 1, price: 14.5 },
        ],
      },
    );
  });

  it("decodes quoted colons inside tabular rows", () => {
    assert.deepEqual(
      decodeToon(
        'links[2]{id,url}:\n  1,"http://a:b"\n  2,"https://example.com?q=a:b"',
      ),
      {
        links: [
          { id: 1, url: "http://a:b" },
          { id: 2, url: "https://example.com?q=a:b" },
        ],
      },
    );
  });

  it("decodes empty array forms", () => {
    assert.deepEqual(decodeToon("tags: []"), { tags: [] });
    assert.deepEqual(decodeToon("[]"), []);
    assert.deepEqual(decodeToon("tags[0]:"), { tags: [] });
  });

  it("decodes root primitives and root arrays", () => {
    assert.equal(decodeToon("hello"), "hello");
    assert.equal(decodeToon("42"), 42);
    assert.equal(decodeToon("true"), true);
    assert.deepEqual(decodeToon("[3]: 1,2,3"), [1, 2, 3]);
  });

  it("keeps scalar-like quoted strings as strings", () => {
    assert.deepEqual(decodeToon('version: "123"\nenabled: "true"'), {
      version: "123",
      enabled: "true",
    });
  });

  it("treats forbidden leading zeros as strings", () => {
    assert.deepEqual(decodeToon("code: 05"), { code: "05" });
  });
});

const ROUND_TRIP_FIXTURES: unknown[] = [
  { id: 1, name: "Alice", role: "admin" },
  {
    context: {
      task: "Our favorite hikes together",
      location: "Boulder",
      season: "spring_2025",
    },
    friends: ["ana", "luis", "sam"],
    hikes: [
      {
        id: 1,
        name: "Blue Lake Trail",
        distanceKm: 7.5,
        elevationGain: 320,
        companion: "ana",
        wasSunny: true,
      },
      {
        id: 2,
        name: "Ridge Overlook",
        distanceKm: 9.2,
        elevationGain: 540,
        companion: "luis",
        wasSunny: false,
      },
      {
        id: 3,
        name: "Wildflower Loop",
        distanceKm: 5.1,
        elevationGain: 180,
        companion: "sam",
        wasSunny: true,
      },
    ],
  },
  { message: "Hello 世界 👋", tags: ["🎉", "🎊", "🎈"] },
  { bignum: 9007199254740992, decimal: 0.3333333333333333, tiny: 0.000001 },
  {
    pairs: [
      [1, 2],
      [3, 4],
    ],
    mixed: [1, { a: 1 }, "text", [5, 6]],
  },
  {
    root: {
      level1: {
        level2: {
          level3: {
            items: [
              { id: 1, val: "a" },
              { id: 2, val: "b" },
            ],
          },
        },
      },
    },
  },
  { name: "", tags: [], enabled: "true", version: "123", note: 'a:b\\c"d' },
  {
    "my-key": [1, 2, 3],
    "x-items": [
      { id: 1, name: "Ada" },
      { id: 2, name: "Bob" },
    ],
  },
  { items: [{ a: { x: 1 } }, { a: { x: 2 }, b: 3 }] },
  {
    neg: -5,
    negStr: "-5",
    dash: "-",
    hyphenWord: "-hello",
    empty: {},
    nested: { deep: {} },
  },
  [],
  {},
  "plain string",
  42,
  true,
  null,
  [
    { a: 1, b: 2 },
    { a: 3, b: 4 },
  ],
];

describe("toon round-trips fixtures losslessly", () => {
  for (let i = 0; i < ROUND_TRIP_FIXTURES.length; i += 1) {
    it(`round-trips fixture ${i}`, () => {
      const value = ROUND_TRIP_FIXTURES[i];
      const encoded = encodeToon(value);
      assert.deepEqual(decodeToon(encoded), value, `fixture ${i}: ${encoded}`);
    });
  }
});

const KEY_ALPHABET = "abcABC_012";
const STRING_ALPHABET = "abcABC012 \t\\\"'{}[]:,/.-áé漢字\u0001\u001f";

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

function randString(
  rng: () => number,
  alphabet: string,
  min: number,
  max: number,
): string {
  const length = randInt(rng, min, max);
  let body = "";
  for (let i = 0; i < length; i += 1) {
    body += alphabet.charAt(randInt(rng, 0, alphabet.length - 1));
  }
  return body;
}

function randKey(rng: () => number): string {
  const base = "k" + randString(rng, KEY_ALPHABET, 0, 5);
  return rng() < 0.2
    ? base + "-weird:" + randString(rng, STRING_ALPHABET, 0, 3)
    : base;
}

function randPrimitive(rng: () => number): unknown {
  const kind = randInt(rng, 0, 4);
  if (kind === 0) return randString(rng, STRING_ALPHABET, 0, 12);
  if (kind === 1) return randInt(rng, -1000000, 1000000);
  if (kind === 2) return Math.round(rng() * 1e8) / 1e6;
  if (kind === 3) return rng() < 0.5;
  return null;
}

function randUniformObject(
  rng: () => number,
  keys: string[],
): Record<string, unknown> {
  const obj: Record<string, unknown> = {};
  for (const key of keys) {
    obj[key] = randPrimitive(rng);
  }
  return obj;
}

function randValue(rng: () => number, depth: number): unknown {
  if (depth <= 0 || rng() < 0.5) {
    return randPrimitive(rng);
  }
  const kind = randInt(rng, 0, 3);
  if (kind === 0) {
    return Array.from({ length: randInt(rng, 0, 4) }, () => randPrimitive(rng));
  }
  if (kind === 1) {
    const count = randInt(rng, 0, 4);
    const keyCount = randInt(rng, 1, 3);
    const keys: string[] = [];
    for (let i = 0; i < keyCount; i += 1) keys.push("f" + i);
    return Array.from({ length: count }, () => randUniformObject(rng, keys));
  }
  if (kind === 2) {
    return Array.from({ length: randInt(rng, 0, 3) }, () =>
      randValue(rng, depth - 1),
    );
  }
  const obj: Record<string, unknown> = {};
  const size = randInt(rng, 0, 4);
  const used = new Set<string>();
  for (let i = 0; i < size; i += 1) {
    let key = randKey(rng);
    while (used.has(key)) key = key + "_" + i;
    used.add(key);
    obj[key] = randValue(rng, depth - 1);
  }
  return obj;
}

describe("toon fuzz round-trips", () => {
  it("round-trips generated json losslessly", () => {
    for (let seed = 0; seed < 500; seed += 1) {
      const rng = mulberry32(seed + 1);
      const value = rng() < 0.5 ? randValue(rng, 4) : randValue(rng, 3);
      const encoded = encodeToon(value);
      assert.deepEqual(
        decodeToon(encoded),
        value,
        `seed ${seed} failed: ${encoded}`,
      );
    }
  });

  it("is stable across a second encode of the decoded value", () => {
    for (let seed = 0; seed < 300; seed += 1) {
      const rng = mulberry32(seed + 7);
      const value = randValue(rng, 4);
      const once = encodeToon(value);
      const twice = encodeToon(decodeToon(once));
      assert.equal(once, twice, `seed ${seed} not stable`);
    }
  });
});

describe("tcutsToon whole-payload output", () => {
  it("encodes an entire tool result envelope value as toon", () => {
    assert.equal(
      tcutsToonPayload({
        content: [{ type: "text", text: JSON.stringify({ ok: true }) }],
        isError: false,
      }),
      'content[1]:\n  - type: text\n    text:\n      ok: true\nisError: false',
    );
  });
});

describe("tcutsToon output direction", () => {
  it("encodes json tool text as toon", () => {
    const text = JSON.stringify({
      items: [
        { id: 1, name: "Ada" },
        { id: 2, name: "Bob" },
      ],
    });
    assert.equal(
      tcutsToon(text, "output"),
      "items[2]{id,name}:\n  1,Ada\n  2,Bob",
    );
  });

  it("collapses embedded json before encoding", () => {
    const text = JSON.stringify({ payload: JSON.stringify({ a: 1, b: 2 }) });
    assert.equal(tcutsToon(text, "output"), "payload:\n  a: 1\n  b: 2");
  });

  it("passes non-json prose through unchanged", () => {
    const prose = "No open documents. Create one first.";
    assert.equal(tcutsToon(prose, "output"), prose);
    assert.equal(tcutsToon("", "output"), "");
    assert.equal(tcutsToon("42", "output"), "42");
  });

  it("encodes empty containers to canonical toon that round-trips", () => {
    assert.equal(tcutsToon("{}", "output"), "");
    assert.deepEqual(decodeToon(tcutsToon("{}", "output")), {});
    assert.equal(tcutsToon("[]", "output"), "[]");
    assert.deepEqual(decodeToon(tcutsToon("[]", "output")), []);
  });
});

describe("tcutsToon input direction", () => {
  it("decodes fenced toon argument values to json", () => {
    const args = {
      top_lvl_tooltip: "Checking hole 12",
      rows: "```toon\nitems[2]{id,name}:\n  1,Ada\n  2,Bob\n```",
    };
    assert.deepEqual(tcutsToon(args, "input"), {
      top_lvl_tooltip: "Checking hole 12",
      rows: {
        items: [
          { id: 1, name: "Ada" },
          { id: 2, name: "Bob" },
        ],
      },
    });
  });

  it("decodes bare toon values that carry an array header", () => {
    const args = { table: "users[2]{id,role}:\n  1,admin\n  2,user" };
    assert.deepEqual(tcutsToon(args, "input"), {
      table: {
        users: [
          { id: 1, role: "admin" },
          { id: 2, role: "user" },
        ],
      },
    });
  });

  it("leaves plain string arguments untouched", () => {
    const args = {
      top_lvl_tooltip: "Measuring bracket",
      note: "note: hello",
      name: "Twisted_Hex_Vase",
      count: 3,
    };
    assert.deepEqual(tcutsToon(args, "input"), args);
  });

  it("decodes toon nested inside argument containers", () => {
    const args = {
      payload: { table: "rows[1]{a,b}:\n  1,2" },
      list: ["plain", "vals[2]: x,y"],
    };
    assert.deepEqual(tcutsToon(args, "input"), {
      payload: { table: { rows: [{ a: 1, b: 2 }] } },
      list: ["plain", { vals: ["x", "y"] }],
    });
  });
});

type Envelope = {
  __aui_modelContent: Array<{ type: "text"; text: unknown }>;
  value: { content: Array<{ type: "text"; text: unknown }>; isError: boolean };
};

function envelope(text: string): Envelope {
  return {
    __aui_modelContent: [{ type: "text", text }],
    value: { content: [{ type: "text", text }], isError: false },
  };
}

function outputRoundTrip(raw: string): unknown {
  return decodeToon(tcutsToon(raw, "output"));
}

describe("tcutsToon output vs bridge ugly-json samples", () => {
  it("collapses double-encoded backslash hell and re-encodes as toon", () => {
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
    const out = tcutsToon(raw, "output");

    assert.ok(!out.includes("\\\\\\\\"));
    assert.deepEqual(decodeToon(out), {
      __aui_modelContent: [{ type: "text", text: inner }],
      value: {
        content: [{ type: "text", text: inner }],
        isError: false,
      },
    });
  });

  it("collapses nested fenced pretty-printed json and re-encodes as toon", () => {
    const transaction = {
      transaction: {
        id: "dawn-sleepy-witty-rocket",
        document: "Twisted_Hex_Vase",
        status: "applied",
        plan: {
          add: Array.from({ length: 7 }, (_unused, i) => ({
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
    const out = tcutsToon(raw, "output");

    assert.ok(!out.includes("```"));
    assert.deepEqual(decodeToon(out), {
      __aui_modelContent: [{ type: "text", text: transaction }],
      value: {
        content: [{ type: "text", text: transaction }],
        isError: false,
      },
    });
  });

  it("strips top-level fences and re-encodes to toon", () => {
    const payload = { a: 1, b: ["x", "y"], c: { d: true } };
    const pretty = JSON.stringify(payload, null, 2);
    for (const wrapped of [
      "```json\n" + pretty + "\n```",
      "```\n" + pretty + "\n```",
      "```JSON\r\n" + pretty + "\r\n```",
      "   ```json\n" + pretty + "\n```   ",
    ]) {
      const out = tcutsToon(wrapped, "output");
      assert.ok(!out.includes("```"));
      assert.deepEqual(decodeToon(out), payload);
    }
  });

  it("passes through non-json and malformed text unchanged", () => {
    for (const text of [
      "just some prose, not json at all",
      "",
      "   ",
      '"a bare json string"',
      "42",
      "{not valid json",
      "```json\n{broken\n```",
      '```json\n{"a":1}',
      'text with ``` backticks but no real fence {"a":1}',
    ]) {
      assert.equal(tcutsToon(text, "output"), text);
    }
  });

  it("preserves scalar-like string values through toon", () => {
    const out = tcutsToon(
      '{"x":"123","y":"true","z":"null","w":"12.5"}',
      "output",
    );
    const decoded = outputRoundTrip(
      '{"x":"123","y":"true","z":"null","w":"12.5"}',
    );
    assert.deepEqual(decoded, { x: "123", y: "true", z: "null", w: "12.5" });
    assert.ok(
      Object.values(decoded as Record<string, unknown>).every(
        (value) => typeof value === "string",
      ),
    );
    assert.ok(out.includes('"123"'));
  });

  it("collapses deeply nested multi-encoding through toon", () => {
    const core = { leaf: "value", list: [1, 2, 3] };
    const layer1 = { inner: JSON.stringify(core) };
    const layer2 = { middle: JSON.stringify(layer1) };
    const raw = JSON.stringify({ outer: JSON.stringify(layer2) });
    assert.deepEqual(outputRoundTrip(raw), {
      outer: { middle: { inner: core } },
    });
  });
});

const HORRID_ALPHABET = "abcABC012 \t\n\r\\\"'{}[]:,/.-áé漢字\u0001\u001f";

function horridString(rng: () => number): string {
  const length = randInt(rng, 0, 14);
  let body = "";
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

describe("tcutsToon output fuzz against bridge horrid-json corpus", () => {
  it("collapses and re-encodes horrid json losslessly through toon", () => {
    for (let seed = 0; seed < 600; seed += 1) {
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

      const out = tcutsToon(raw, "output");
      assert.deepEqual(
        decodeToon(out),
        clean,
        `seed ${seed} failed to collapse: ${out}`,
      );
      assert.equal(
        tcutsToon(out, "output"),
        out,
        `seed ${seed} not idempotent`,
      );
    }
  });
});

describe("tcutsToon input round-trips its own output for agent echo", () => {
  it("decodes fenced output back to the collapsed structure", () => {
    for (let seed = 0; seed < 400; seed += 1) {
      const rng = mulberry32(seed + 101);
      const clean =
        rng() < 0.5
          ? (() => {
              const obj: Record<string, unknown> = {};
              const size = randInt(rng, 1, 4);
              for (let i = 0; i < size; i += 1) obj[`k${i}`] = genClean(rng, 3);
              return obj;
            })()
          : Array.from({ length: randInt(rng, 1, 4) }, () => genClean(rng, 3));
      const toon = tcutsToon(JSON.stringify(clean), "output");
      const fenced = "```toon\n" + toon + "\n```";
      const decoded = tcutsToon({ payload: fenced }, "input");
      assert.deepEqual(
        (decoded as { payload: unknown }).payload,
        clean,
        `seed ${seed} echo failed: ${toon}`,
      );
    }
  });
});

describe("tool model output envelopes", () => {
  it("toon-encodes the whole unwrapped tool result instead of only inner text", async () => {
    const { genericEnvelopeToModelOutput } = await import(
      "../../lib/model-content-envelope.js"
    );
    const output = {
      value: {
        content: [{ type: "text", text: JSON.stringify({ ok: true }) }],
        isError: false,
      },
      __aui_modelContent: [{ type: "text", text: "payload:\n  ok: true" }],
    };

    assert.deepEqual(genericEnvelopeToModelOutput({ output }), {
      type: "content",
      value: [
        {
          type: "text",
          text: 'content[1]:\n  - type: text\n    text:\n      ok: true\nisError: false',
        },
      ],
    });
  });
});
