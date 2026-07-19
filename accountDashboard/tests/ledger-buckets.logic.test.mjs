import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const ledger = loadTsModule("accountDashboard/lib/ledger.ts");

const NOW = new Date("2026-07-19T00:00:00.000Z");
const FUTURE = new Date("2026-08-19T00:00:00.000Z");
const PAST = new Date("2026-07-01T00:00:00.000Z");

function grant(bucket, amountMicros, expiresAt = null) {
  return { bucket, entryType: "grant", amountMicros, expiresAt };
}

function debit(bucket, amountMicros) {
  return { bucket, entryType: "debit", amountMicros, expiresAt: null };
}

describe("summarizeBuckets", () => {
  it("splits plan and managed lots and captures grant expiry", () => {
    const { planNet, managed } = ledger.summarizeBuckets([
      grant("plan", 20_000_000n),
      debit("plan", -5_000_000n),
      grant("promo:credgr_1", 10_000_000n, FUTURE),
      debit("promo:credgr_1", -1_000_000n),
    ]);
    assert.equal(planNet, 15_000_000n);
    assert.equal(managed.length, 1);
    assert.equal(managed[0].bucket, "promo:credgr_1");
    assert.equal(managed[0].net, 9_000_000n);
    assert.equal(managed[0].expiresAt.getTime(), FUTURE.getTime());
  });

  it("tracks paid lots as managed alongside promo", () => {
    const { planNet, managed } = ledger.summarizeBuckets([
      grant("plan", 8_000_000n),
      grant("paid:credgr_paid", 6_000_000n, FUTURE),
      debit("paid:credgr_paid", -1_000_000n),
    ]);
    assert.equal(planNet, 8_000_000n);
    assert.equal(managed.length, 1);
    assert.equal(managed[0].bucket, "paid:credgr_paid");
    assert.equal(managed[0].net, 5_000_000n);
    assert.equal(managed[0].expiresAt.getTime(), FUTURE.getTime());
  });

  it("treats null and legacy buckets as plan", () => {
    const { planNet, managed } = ledger.summarizeBuckets([
      grant(null, 3_000_000n),
      grant("plan", 2_000_000n),
    ]);
    assert.equal(planNet, 5_000_000n);
    assert.equal(managed.length, 0);
  });
});

describe("computeSpendableMicros", () => {
  it("sums plan and active promo lots", () => {
    const total = ledger.computeSpendableMicros(
      [
        grant("plan", 16_000_000n),
        grant("promo:credgr_1", 10_000_000n, FUTURE),
      ],
      NOW,
    );
    assert.equal(total, 26_000_000n);
  });

  it("excludes promo lots past their expiry", () => {
    const total = ledger.computeSpendableMicros(
      [grant("plan", 16_000_000n), grant("promo:credgr_1", 10_000_000n, PAST)],
      NOW,
    );
    assert.equal(total, 16_000_000n);
  });

  it("never returns negative", () => {
    const total = ledger.computeSpendableMicros(
      [grant("plan", 5_000_000n), debit("plan", -9_000_000n)],
      NOW,
    );
    assert.equal(total, 0n);
  });

  it("keeps a promo lot with no expiry spendable", () => {
    const total = ledger.computeSpendableMicros(
      [grant("promo:credgr_1", 4_000_000n, null)],
      NOW,
    );
    assert.equal(total, 4_000_000n);
  });

  it("counts active paid lots and excludes expired ones", () => {
    const active = ledger.computeSpendableMicros(
      [grant("plan", 2_000_000n), grant("paid:credgr_p", 7_000_000n, FUTURE)],
      NOW,
    );
    assert.equal(active, 9_000_000n);

    const expired = ledger.computeSpendableMicros(
      [grant("plan", 2_000_000n), grant("paid:credgr_p", 7_000_000n, PAST)],
      NOW,
    );
    assert.equal(expired, 2_000_000n);
  });
});

describe("allocatePromoFirst", () => {
  it("draws entirely from promo when it covers the debit", () => {
    const allocations = ledger.allocatePromoFirst({
      rows: [
        grant("plan", 16_000_000n),
        grant("promo:credgr_1", 10_000_000n, FUTURE),
      ],
      creditPortionMicros: 4_000_000n,
      now: NOW,
    });
    assert.deepEqual(allocations, [
      { bucket: "promo:credgr_1", amountMicros: 4_000_000n },
    ]);
  });

  it("spends promo first then falls back to plan for the remainder", () => {
    const allocations = ledger.allocatePromoFirst({
      rows: [
        grant("plan", 16_000_000n),
        grant("promo:credgr_1", 3_000_000n, FUTURE),
      ],
      creditPortionMicros: 5_000_000n,
      now: NOW,
    });
    assert.deepEqual(allocations, [
      { bucket: "promo:credgr_1", amountMicros: 3_000_000n },
      { bucket: "plan", amountMicros: 2_000_000n },
    ]);
  });

  it("burns the soonest-expiring promo lot first", () => {
    const soon = new Date("2026-07-25T00:00:00.000Z");
    const later = new Date("2026-08-15T00:00:00.000Z");
    const allocations = ledger.allocatePromoFirst({
      rows: [
        grant("promo:credgr_later", 2_000_000n, later),
        grant("promo:credgr_soon", 2_000_000n, soon),
      ],
      creditPortionMicros: 3_000_000n,
      now: NOW,
    });
    assert.deepEqual(allocations, [
      { bucket: "promo:credgr_soon", amountMicros: 2_000_000n },
      { bucket: "promo:credgr_later", amountMicros: 1_000_000n },
    ]);
  });

  it("skips expired promo lots and uses plan", () => {
    const allocations = ledger.allocatePromoFirst({
      rows: [
        grant("plan", 16_000_000n),
        grant("promo:credgr_1", 10_000_000n, PAST),
      ],
      creditPortionMicros: 4_000_000n,
      now: NOW,
    });
    assert.deepEqual(allocations, [
      { bucket: "plan", amountMicros: 4_000_000n },
    ]);
  });

  it("returns nothing for a zero debit", () => {
    const allocations = ledger.allocatePromoFirst({
      rows: [grant("plan", 16_000_000n)],
      creditPortionMicros: 0n,
      now: NOW,
    });
    assert.deepEqual(allocations, []);
  });

  it("spends managed lots by expiry across promo and paid before plan", () => {
    const soon = new Date("2026-07-25T00:00:00.000Z");
    const later = new Date("2026-08-15T00:00:00.000Z");
    const allocations = ledger.allocatePromoFirst({
      rows: [
        grant("plan", 10_000_000n),
        grant("paid:credgr_paid", 2_000_000n, later),
        grant("promo:credgr_promo", 2_000_000n, soon),
      ],
      creditPortionMicros: 5_000_000n,
      now: NOW,
    });
    assert.deepEqual(allocations, [
      { bucket: "promo:credgr_promo", amountMicros: 2_000_000n },
      { bucket: "paid:credgr_paid", amountMicros: 2_000_000n },
      { bucket: "plan", amountMicros: 1_000_000n },
    ]);
  });
});
