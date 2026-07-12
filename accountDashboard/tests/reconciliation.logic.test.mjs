import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

// The TS module loader caches by path, so reconciliation.ts is loaded ONCE with
// mocks that read from this mutable state. Each test sets the state it needs.
const state = {
  overagePriceId: "price_overage",
  meterId: "mtr_1",
  pages: [],
  overageUsd: 0,
  unitsPerUsd: 100,
};

// Fake Stripe whose `listEventSummaries` returns an async-iterable spanning
// multiple pages, mirroring Stripe Node's auto-pagination. Reconciliation must
// iterate every page; summing only the first would undercount metered usage
// and report false drift against the ledger.
function fakeStripe() {
  return {
    prices: {
      async retrieve() {
        return { recurring: { meter: state.meterId } };
      },
    },
    billing: {
      meters: {
        listEventSummaries() {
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
    getOverageTotalMicros: async () => BigInt(Math.round(state.overageUsd * 1e6)),
  },
});

describe("reconcileCustomerOverage", () => {
  beforeEach(() => {
    state.overagePriceId = "price_overage";
    state.meterId = "mtr_1";
    state.pages = [];
    state.overageUsd = 0;
    state.unitsPerUsd = 100;
  });

  it("sums metered usage across ALL summary pages, not just the first", async () => {
    // 3 pages, 100 units each -> 300 units total. At 100 units/USD that is
    // $3.00 metered, which must match the $3.00 ledger overage (no drift).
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
    // 1000 units / 100 = $10 metered vs $3 ledger => -$7 drift.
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

  it("is within tolerance for sub-cent drift", async () => {
    // 305 units / 100 = $3.05 metered vs $3.045 ledger => $0.005 drift <= $0.01.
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
