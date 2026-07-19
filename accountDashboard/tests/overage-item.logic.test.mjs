import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const state = {
  items: [],
  createCalls: [],
  updateCalls: [],
};

function fakeStripe() {
  return {
    subscriptions: {
      retrieve: async () => ({ items: { data: state.items } }),
    },
    subscriptionItems: {
      create: async (...args) => state.createCalls.push(args),
      update: async (...args) => state.updateCalls.push(args),
    },
  };
}

const overageItem = loadTsModule("accountDashboard/lib/overage-item.ts", {
  "@/lib/stripe": { getStripe: async () => fakeStripe() },
  "@/lib/plans": { STRIPE_OVERAGE_PRICE_ID: "price_overage" },
  "@/lib/billing-meter": { getMeterUnitsPerUsd: () => 1_000_000 },
});

describe("Stripe overage item invoice thresholds", () => {
  beforeEach(() => {
    state.items = [];
    state.createCalls = [];
    state.updateCalls = [];
  });

  it("creates a metered item with the plan soft threshold when no limit is set", async () => {
    assert.equal(
      await overageItem.ensureOverageItem("sub_1", "pro", null),
      true,
    );
    assert.equal(state.createCalls.length, 1);
    assert.deepEqual(state.createCalls[0][0].billing_thresholds, {
      usage_gte: 37_500_000,
    });
  });

  it("bases the threshold on a configured limit below the plan cap", async () => {
    assert.equal(await overageItem.ensureOverageItem("sub_1", "pro", 10), true);
    assert.equal(state.createCalls.length, 1);
    assert.deepEqual(state.createCalls[0][0].billing_thresholds, {
      usage_gte: 7_500_000,
    });
  });

  it("updates an existing item when the effective threshold changed", async () => {
    state.items = [
      {
        id: "si_1",
        price: { id: "price_overage" },
        billing_thresholds: { usage_gte: 37_500_000 },
      },
    ];
    assert.equal(
      await overageItem.ensureOverageItem("sub_1", "power", 20),
      true,
    );
    assert.equal(state.createCalls.length, 0);
    assert.equal(state.updateCalls.length, 1);
    assert.deepEqual(state.updateCalls[0][1].billing_thresholds, {
      usage_gte: 15_000_000,
    });
  });

  it("does not write when the threshold is already correct", async () => {
    state.items = [
      {
        id: "si_1",
        price: { id: "price_overage" },
        billing_thresholds: { usage_gte: 375_000_000 },
      },
    ];
    assert.equal(
      await overageItem.ensureOverageItem("sub_1", "ultra", null),
      true,
    );
    assert.equal(state.createCalls.length, 0);
    assert.equal(state.updateCalls.length, 0);
  });

  it("returns false when the effective limit yields no billable threshold", async () => {
    assert.equal(await overageItem.ensureOverageItem("sub_1", "pro", 0), false);
    assert.equal(state.createCalls.length, 0);
    assert.equal(state.updateCalls.length, 0);
  });
});
