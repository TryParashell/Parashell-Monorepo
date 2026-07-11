import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

function fakeRedis() {
  const store = new Map();
  return {
    store,
    eval: async (_script, keys, args) => {
      const reservedK = keys[0];
      const seenK = keys[1];

      if (args.length === 0) {
        const seen = store.get(seenK);
        if (seen === undefined) return 0;
        const billed = Number(seen);
        let remaining = Number(store.get(reservedK) ?? 0) - billed;
        if (remaining < 0) remaining = 0;
        store.set(reservedK, remaining);
        store.delete(seenK);
        return billed;
      }

      const seen = store.get(seenK);
      if (seen !== undefined) return Number(seen);

      const reserved = Number(store.get(reservedK) ?? 0);
      const [balance, raw, cm, om, overages] = args.map(Number);
      let billed = 0;
      if (raw > 0) {
        let available = balance - reserved;
        if (available < 0) available = 0;
        const normal = Math.floor((raw * cm) / 1000);
        if (normal <= available) {
          billed = normal;
        } else if (overages === 0) {
          billed = available;
        } else {
          const rawCovered = Math.floor((available * 1000) / cm);
          let rawOverage = raw - rawCovered;
          if (rawOverage < 0) rawOverage = 0;
          billed = available + Math.floor((rawOverage * om) / 1000);
        }
        if (billed < 0) billed = 0;
      }
      store.set(reservedK, reserved + billed);
      store.set(seenK, billed);
      return billed;
    },
  };
}

const state = { redis: null };

const mod = loadTsModule("accountDashboard/lib/usage-reservation.ts", {
  "@/lib/redis": { getRedis: () => state.redis },
});

const MARKUPS = { creditMarkup: 1.25, overageMarkup: 1.5 };

describe("reserveAndBill fallback (no redis)", () => {
  beforeEach(() => {
    state.redis = null;
  });

  it("clamps to balance when overages are off, matching computeBilledUsd", async () => {
    const billed = await mod.reserveAndBill({
      stripeCustomerId: "cus_1",
      rawUsd: 0.2,
      balanceUsd: 0.125,
      ...MARKUPS,
      overagesEnabled: false,
      idempotencyKey: "k1",
    });
    assert.ok(Math.abs(billed - 0.125) < 1e-9);
  });
});

describe("reserveAndBill with redis reservation", () => {
  beforeEach(() => {
    state.redis = fakeRedis();
  });

  it("prevents two concurrent completions from double-spending credits", async () => {
    const base = {
      stripeCustomerId: "cus_1",
      rawUsd: 0.1,
      balanceUsd: 0.1,
      ...MARKUPS,
      overagesEnabled: false,
    };
    const first = await mod.reserveAndBill({ ...base, idempotencyKey: "a" });
    const second = await mod.reserveAndBill({ ...base, idempotencyKey: "b" });

    assert.ok(Math.abs(first - 0.1) < 1e-9);
    assert.equal(second, 0);
  });

  it("is idempotent for a repeated idempotency key", async () => {
    const params = {
      stripeCustomerId: "cus_3",
      rawUsd: 0.1,
      balanceUsd: 0.1,
      ...MARKUPS,
      overagesEnabled: false,
      idempotencyKey: "same",
    };
    const first = await mod.reserveAndBill(params);
    const second = await mod.reserveAndBill(params);

    assert.ok(Math.abs(first - 0.1) < 1e-9);
    assert.ok(Math.abs(second - 0.1) < 1e-9);
    assert.equal(state.redis.store.get("billing:reserved:cus_3"), 100000);
  });

  it("frees credits when a reservation is released after a failed report", async () => {
    const base = {
      stripeCustomerId: "cus_4",
      rawUsd: 0.1,
      balanceUsd: 0.1,
      ...MARKUPS,
      overagesEnabled: false,
    };
    const first = await mod.reserveAndBill({ ...base, idempotencyKey: "x" });
    assert.ok(Math.abs(first - 0.1) < 1e-9);

    await mod.releaseReservation({
      stripeCustomerId: "cus_4",
      idempotencyKey: "x",
    });
    assert.equal(state.redis.store.get("billing:reserved:cus_4"), 0);

    const retry = await mod.reserveAndBill({ ...base, idempotencyKey: "y" });
    assert.ok(Math.abs(retry - 0.1) < 1e-9);
  });

  it("bills the overage split against the reservation-adjusted balance", async () => {
    const base = {
      stripeCustomerId: "cus_2",
      ...MARKUPS,
      overagesEnabled: true,
    };
    const first = await mod.reserveAndBill({
      ...base,
      rawUsd: 0.08,
      balanceUsd: 0.125,
      idempotencyKey: "o1",
    });
    assert.ok(Math.abs(first - 0.1) < 1e-9);

    const second = await mod.reserveAndBill({
      ...base,
      rawUsd: 0.2,
      balanceUsd: 0.125,
      idempotencyKey: "o2",
    });
    assert.ok(Math.abs(second - 0.295) < 1e-9);
  });
});
