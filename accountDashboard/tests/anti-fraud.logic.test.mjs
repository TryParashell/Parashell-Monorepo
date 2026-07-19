import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const subscriptionState = {
  planSlug: "free",
  status: "active",
  isActive: true,
  currentPeriodEnd: null,
  cancelAtPeriodEnd: false,
  subscriptionId: "sub_free_1",
};

let selectRows = [];

function makeFakeDb(preloadHashes = [], preloadLedgerKeys = []) {
  const state = {
    hashes: new Set(preloadHashes),
    ledgerKeys: new Set(preloadLedgerKeys),
    grants: [],
  };

  function insertBuilder() {
    let rows = [];
    const builder = {
      values(value) {
        rows = Array.isArray(value) ? value : [value];
        return builder;
      },
      onConflictDoNothing() {
        return builder;
      },
      async returning() {
        const inserted = [];
        for (const row of rows) {
          if ("idempotencyKey" in row) {
            if (!state.ledgerKeys.has(row.idempotencyKey)) {
              state.ledgerKeys.add(row.idempotencyKey);
              if (row.entryType === "grant") {
                state.grants.push(row);
              }
              inserted.push({ id: BigInt(state.ledgerKeys.size) });
            }
          } else if ("hash" in row) {
            if (!state.hashes.has(row.hash)) {
              state.hashes.add(row.hash);
              inserted.push({ hash: row.hash });
            }
          }
        }
        return inserted;
      },
      then(resolve, reject) {
        try {
          for (const row of rows) {
            if ("idempotencyKey" in row) {
              if (!state.ledgerKeys.has(row.idempotencyKey)) {
                state.ledgerKeys.add(row.idempotencyKey);
                if (row.entryType === "grant") {
                  state.grants.push(row);
                }
              }
            } else if ("hash" in row) {
              state.hashes.add(row.hash);
            }
          }
          resolve(undefined);
        } catch (err) {
          reject(err);
        }
      },
    };
    return builder;
  }

  function selectBuilder() {
    const builder = {
      from: () => builder,
      where: () => builder,
      orderBy: () => builder,
      async limit() {
        return selectRows;
      },
    };
    return builder;
  }

  const handle = {
    _state: state,
    insert: insertBuilder,
    select: selectBuilder,
    async transaction(cb) {
      return cb(handle);
    },
  };
  return handle;
}

let fakeDb = makeFakeDb();

const antiFraud = loadTsModule("accountDashboard/lib/anti-fraud.ts", {
  "@/lib/db": { getDb: async () => fakeDb },
  "@/lib/ledger": { PLAN_BUCKET: "plan" },
  "@/lib/user": { getUserByWorkosId: async () => null },
  "@/lib/subscription": {
    getSubscriptionState: async () => subscriptionState,
  },
  "@/lib/stripe-fingerprint": { resolveCardFingerprint: async () => null },
});

describe("anti-fraud normalization and hashing", () => {
  it("normalizes email by trimming and lowercasing", () => {
    assert.equal(antiFraud.normalizeEmail("  Foo@Bar.COM "), "foo@bar.com");
  });

  it("normalizes full name to uppercase A-Z only", () => {
    assert.equal(
      antiFraud.normalizeFullName("John O'Brien-Smith 3"),
      "JOHNOBRIENSMITH",
    );
    assert.equal(antiFraud.normalizeFullName("josé"), "JOS");
  });

  it("produces a 64-char hex sha-256 digest", () => {
    const digest = antiFraud.sha256Hex("hello");
    assert.match(digest, /^[0-9a-f]{64}$/);
    assert.equal(digest, antiFraud.sha256Hex("hello"));
    assert.notEqual(digest, antiFraud.sha256Hex("world"));
  });

  it("computes a deduped hash set across fingerprint, email, and name", () => {
    const hashes = antiFraud.computeIdentityHashes({
      cardFingerprint: "fp_abc",
      email: "A@B.com",
      fullName: "John Smith",
    });
    assert.equal(hashes.length, 3);
    assert.equal(new Set(hashes).size, 3);
  });

  it("skips missing identity fields", () => {
    assert.deepEqual(
      antiFraud.computeIdentityHashes({ email: "", fullName: null }),
      [],
    );
    assert.deepEqual(
      antiFraud.computeIdentityHashes({ cardFingerprint: " " }),
      [],
    );
  });
});

describe("gateFreePlanGrant", () => {
  const identity = {
    cardFingerprint: "fp_shared",
    email: "abuser@example.com",
    fullName: "Jane Doe",
  };

  beforeEach(() => {
    fakeDb = makeFakeDb();
  });

  it("grants and records hashes for a brand-new identity", async () => {
    const decision = await antiFraud.gateFreePlanGrant({
      stripeCustomerId: "cus_new",
      invoiceId: "inv_new",
      subscriptionId: "sub_new",
      cycleId: "sub_new:none",
      grantMicros: 5_000_000n,
      planSlug: "free",
      identity,
    });

    assert.equal(decision.blocked, false);
    assert.equal(decision.granted, true);
    assert.equal(decision.alreadyDecided, false);
    assert.equal(fakeDb._state.hashes.size, 3);
    assert.ok(fakeDb._state.ledgerKeys.has("grant_plan_credits_inv_new"));
    assert.equal(fakeDb._state.grants.length, 1);
    assert.equal(fakeDb._state.grants[0].amountMicros, 5_000_000n);
  });

  it("blocks the grant when an identity hash already exists", async () => {
    const emailHash = antiFraud.sha256Hex(
      antiFraud.normalizeEmail(identity.email),
    );
    fakeDb = makeFakeDb([emailHash]);

    const decision = await antiFraud.gateFreePlanGrant({
      stripeCustomerId: "cus_repeat",
      invoiceId: "inv_repeat",
      subscriptionId: "sub_repeat",
      cycleId: "sub_repeat:none",
      grantMicros: 5_000_000n,
      planSlug: "free",
      identity,
    });

    assert.equal(decision.blocked, true);
    assert.equal(decision.granted, false);
    assert.deepEqual(decision.matchedHashes, [emailHash]);
    assert.ok(fakeDb._state.ledgerKeys.has("free_promo_blocked_inv_repeat"));
    assert.equal(
      fakeDb._state.ledgerKeys.has("grant_plan_credits_inv_repeat"),
      false,
    );
    assert.equal(fakeDb._state.grants.length, 0);
  });

  it("is idempotent when the invoice was already decided", async () => {
    fakeDb = makeFakeDb([], ["free_fraud_decision_inv_dup"]);

    const decision = await antiFraud.gateFreePlanGrant({
      stripeCustomerId: "cus_dup",
      invoiceId: "inv_dup",
      subscriptionId: "sub_dup",
      cycleId: "sub_dup:none",
      grantMicros: 5_000_000n,
      planSlug: "free",
      identity,
    });

    assert.equal(decision.alreadyDecided, true);
    assert.equal(decision.blocked, false);
    assert.equal(decision.granted, false);
    assert.equal(fakeDb._state.grants.length, 0);
    assert.equal(fakeDb._state.hashes.size, 0);
  });
});

describe("resolveFreePromoBlock", () => {
  beforeEach(() => {
    fakeDb = makeFakeDb();
    selectRows = [];
  });

  it("returns not blocked when there is no block marker", async () => {
    selectRows = [];
    const state = await antiFraud.resolveFreePromoBlock("cus_clean");
    assert.deepEqual(state, { blocked: false, subscriptionId: null });
  });

  it("flags blocked when the current free subscription matches the marker", async () => {
    selectRows = [{ metadata: { subscription_id: "sub_free_1" } }];
    const state = await antiFraud.resolveFreePromoBlock("cus_blocked");
    assert.equal(state.blocked, true);
    assert.equal(state.subscriptionId, "sub_free_1");
  });

  it("does not flag when the marker is for a different subscription", async () => {
    selectRows = [{ metadata: { subscription_id: "sub_other" } }];
    const state = await antiFraud.resolveFreePromoBlock("cus_upgraded");
    assert.equal(state.blocked, false);
    assert.equal(state.subscriptionId, "sub_other");
  });

  it("returns not blocked for a missing customer", async () => {
    const state = await antiFraud.resolveFreePromoBlock(null);
    assert.deepEqual(state, { blocked: false, subscriptionId: null });
  });
});
