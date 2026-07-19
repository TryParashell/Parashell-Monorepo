import { describe, it } from "node:test";
import assert from "node:assert/strict";

import { encodeToon } from "../../lib/toon/encode";
import { decodeToon } from "../../lib/toon/decode";
import { tcutsToon } from "../../lib/mcp/tcuts-toon";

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
