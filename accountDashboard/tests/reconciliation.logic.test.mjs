import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const state = {
  overagePriceId: "price_overage",
  meterId: "mtr_1",
  pages: [],
  overageUsd: 0,
  unitsPerUsd: 100,
  lastSummaryArgs: null,
};

function fakeStripe() {
  return {
    prices: {
      async retrieve() {
        return { recurring: { meter: state.meterId } };
      },
    },
    billing: {
      meters: {
        listEventSummaries(meterId, args) {
          state.lastSummaryArgs = args;
          const all = state.pages.flat();
          return {
            data: state.pages[0] ?? [],
            async *[Symbol.asyncIterator]() {
              for (const item of all) {
                yield item;
              }
            },
          };
        },
      },
    },
  };
}

function summary(aggregated_value) {
  return { aggregated_value };
}

const recon = loadTsModule("accountDashboard/lib/reconciliation.ts", {
  "@/lib/stripe": { getStripe: async () => fakeStripe() },
  "@/lib/plans": {
    get STRIPE_OVERAGE_PRICE_ID() {
      return state.overagePriceId;
    },
  },
  "@/lib/billing-meter": { getMeterUnitsPerUsd: () => state.unitsPerUsd },
  "@/lib/ledger": {
    MICROS_PER_USD: 1_000_000,
    microsToUsd: (micros) => Number(micros) / 1_000_000,
    getOverageTotalMicros: async () =>
      BigInt(Math.round(state.overageUsd * 1e6)),
  },
});

describe("reconcileCustomerOverage", () => {
  beforeEach(() => {
    state.overagePriceId = "price_overage";
    state.meterId = "mtr_1";
    state.pages = [];
    state.overageUsd = 0;
    state.unitsPerUsd = 100;
    state.lastSummaryArgs = null;
  });

  it("sums metered usage across ALL summary pages, not just the first", async () => {
    state.pages = [[summary(100)], [summary(100)], [summary(100)]];
    state.overageUsd = 3;

    const res = await recon.reconcileCustomerOverage({
      stripeCustomerId: "cus_paged",
      startTime: 0,
      endTime: 999,
    });

    assert.equal(res.stripeMeteredUsd, 3);
    assert.equal(res.ledgerOverageUsd, 3);
    assert.equal(res.differenceUsd, 0);
    assert.equal(res.withinTolerance, true);
  });

  it("reports drift when Stripe metered usage exceeds the ledger", async () => {
    state.pages = [[summary(500)], [summary(500)]];
    state.overageUsd = 3;

    const res = await recon.reconcileCustomerOverage({
      stripeCustomerId: "cus_drift",
      startTime: 0,
      endTime: 999,
    });
    assert.equal(res.stripeMeteredUsd, 10);
    assert.equal(res.differenceUsd, -7);
    assert.equal(res.withinTolerance, false);
  });

  it("treats no configured overage price as zero metered usage", async () => {
    state.overagePriceId = "";
    state.overageUsd = 0;

    const res = await recon.reconcileCustomerOverage({
      stripeCustomerId: "cus_none",
      startTime: 0,
      endTime: 1,
    });
    assert.equal(res.stripeMeteredUsd, 0);
    assert.equal(res.ledgerOverageUsd, 0);
    assert.equal(res.withinTolerance, true);
  });

  it("aligns start_time down and end_time up to minute boundaries for Stripe", async () => {
    state.pages = [[summary(100)]];
    state.overageUsd = 1;

    await recon.reconcileCustomerOverage({
      stripeCustomerId: "cus_align",
      startTime: 1_700_000_037,
      endTime: 1_700_000_101,
    });

    assert.notEqual(state.lastSummaryArgs, null);
    assert.equal(state.lastSummaryArgs.start_time % 60, 0);
    assert.equal(state.lastSummaryArgs.end_time % 60, 0);
    assert.equal(state.lastSummaryArgs.start_time, 1_700_000_040 - 60);
    assert.equal(state.lastSummaryArgs.end_time, 1_700_000_160 - 0);
  });

  it("is within tolerance for sub-cent drift", async () => {
    state.pages = [[summary(305)]];
    state.overageUsd = 3.045;

    const res = await recon.reconcileCustomerOverage({
      stripeCustomerId: "cus_tol",
      startTime: 0,
      endTime: 1,
    });
    assert.equal(res.stripeMeteredUsd, 3.05);
    assert.equal(Math.abs(res.differenceUsd) <= 0.01, true);
    assert.equal(res.withinTolerance, true);
  });
});
