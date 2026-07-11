import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

function fakeRedis() {
  const store = new Map();
  return {
    eval: async (_script, keys, args) => {
      const key = keys[0];
      const reserved = Number(store.get(key) ?? 0);
      const [balance, raw, cm, om, overages] = args.map(Number);
      if (raw <= 0) return 0;
      let available = balance - reserved;
      if (available < 0) available = 0;
      const normal = Math.floor((raw * cm) / 1000);
      let billed;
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
      store.set(key, reserved + billed);
      return billed;
    },
  };
}

const state = { redis: null };

const mod = loadTsModule("accountDashboard/lib/usage-reservation.ts", {
  "@/lib/redis": { getRedis: () => state.redis },
});

describe("reserveAndBill fallback (no redis)", () => {
  beforeEach(() => {
    state.redis = null;
  });

  it("clamps to balance when overages are off, matching computeBilledUsd", async () => {
    const billed = await mod.reserveAndBill({
      stripeCustomerId: "cus_1",
      rawUsd: 0.2,
      balanceUsd: 0.125,
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: false,
    });
    assert.ok(Math.abs(billed - 0.125) < 1e-9);
  });
});

describe("reserveAndBill with redis reservation", () => {
  beforeEach(() => {
    state.redis = fakeRedis();
  });

  it("prevents two concurrent completions from double-spending credits", async () => {
    const params = {
      stripeCustomerId: "cus_1",
      rawUsd: 0.1,
      balanceUsd: 0.1,
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: false,
    };

    const first = await mod.reserveAndBill(params);
    const second = await mod.reserveAndBill(params);

    assert.ok(Math.abs(first - 0.1) < 1e-9);
    assert.equal(second, 0);
  });

  it("bills the overage split against the reservation-adjusted balance", async () => {
    const base = {
      stripeCustomerId: "cus_2",
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: true,
    };

    const first = await mod.reserveAndBill({
      ...base,
      rawUsd: 0.08,
      balanceUsd: 0.125,
    });
    assert.ok(Math.abs(first - 0.1) < 1e-9);

    const second = await mod.reserveAndBill({
      ...base,
      rawUsd: 0.2,
      balanceUsd: 0.125,
    });
    assert.ok(Math.abs(second - 0.295) < 1e-9);
  });
});
