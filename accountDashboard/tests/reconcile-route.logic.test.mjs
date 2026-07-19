import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const state = {
  subscription: null,
  ensureCalls: [],
  reconcileCalls: [],
};

const route = loadTsModule(
  "accountDashboard/app/api/internal/billing/reconcile/route.ts",
  {
    "next/server": {
      NextResponse: {
        json: (body, init) => ({ body, status: init?.status ?? 200 }),
      },
    },
    "@/lib/internal-auth": { verifyInternalSecret: () => true },
    "@/lib/subscription": {
      getSubscriptionState: async () => state.subscription,
    },
    "@/lib/plans": {
      planAllowsOverages: (slug) => slug !== "free",
    },
    "@/lib/user": {
      getUserByStripeCustomerId: async () => ({
        stripeCustomerId: "cus_1",
        monthlyOverageLimitMicros: null,
      }),
    },
    "@/lib/ledger": {
      microsToUsd: (m) => Number(m) / 1_000_000,
    },
    "@/lib/overage-item": {
      ensureOverageItem: async (...args) => {
        state.ensureCalls.push(args);
        return true;
      },
    },
    "@/lib/reconciliation": {
      reconcileCustomerOverage: async (params) => {
        state.reconcileCalls.push(params);
        return {
          ledgerOverageUsd: 0,
          stripeMeteredUsd: 0,
          differenceUsd: 0,
          withinTolerance: true,
        };
      },
    },
  },
);

function request() {
  return {
    json: async () => ({ stripeCustomerId: "cus_1" }),
  };
}

describe("billing reconciliation control backfill", () => {
  beforeEach(() => {
    state.ensureCalls = [];
    state.reconcileCalls = [];
  });

  it("repairs the threshold for an existing active paid subscription", async () => {
    state.subscription = {
      isActive: true,
      subscriptionId: "sub_1",
      planSlug: "power",
    };
    const response = await route.POST(request());
    assert.equal(response.status, 200);
    assert.deepEqual(state.ensureCalls, [["sub_1", "power", null]]);
    assert.equal(state.reconcileCalls.length, 1);
  });

  it("does not alter a delinquent subscription during reconciliation", async () => {
    state.subscription = {
      isActive: false,
      subscriptionId: "sub_1",
      planSlug: "pro",
    };
    const response = await route.POST(request());
    assert.equal(response.status, 200);
    assert.deepEqual(state.ensureCalls, []);
    assert.equal(state.reconcileCalls.length, 1);
  });
});
