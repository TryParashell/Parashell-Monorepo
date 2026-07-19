import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

function nextResponseMock() {
  return {
    NextResponse: {
      json: (body, init) => ({ body, status: init?.status ?? 200 }),
    },
  };
}

function jsonRequest(payload) {
  return {
    headers: { get: () => null },
    json: async () => payload,
  };
}

const overagesState = {
  subscription: null,
  ensured: false,
  setCalls: [],
  limitCalls: [],
};

const overagesRoute = loadTsModule(
  "accountDashboard/app/api/settings/overages/route.ts",
  {
    "@workos-inc/authkit-nextjs": {
      withAuth: async () => ({ user: { id: "u1", email: "u@x.test" } }),
    },
    "next/server": nextResponseMock(),
    "@/lib/user": {
      getUserByWorkosId: async () => ({
        workosId: "u1",
        stripeCustomerId: "cus_1",
      }),
      setOveragesEnabled: async (_id, enabled) => {
        overagesState.setCalls.push(enabled);
        return { overagesEnabled: enabled };
      },
      setMonthlyOverageLimitMicros: async (_id, micros) => {
        overagesState.limitCalls.push(micros);
        return { monthlyOverageLimitMicros: micros };
      },
    },
    "@/lib/subscription": {
      getSubscriptionState: async () => overagesState.subscription,
    },
    "@/lib/overage-item": {
      ensureOverageItem: async () => overagesState.ensured,
    },
    "@/lib/ledger": {
      usdToMicros: (n) => BigInt(Math.round(n * 1_000_000)),
    },
  },
);

const usageState = {
  decision: null,
  reportCalls: [],
  debitResult: null,
  debitParams: null,
  markMeteredCalls: [],
  reportShouldThrow: false,
  markShouldThrow: false,
  thresholdCalls: [],
};

const usageRoute = loadTsModule(
  "accountDashboard/app/api/internal/billing/usage/route.ts",
  {
    "next/server": nextResponseMock(),
    "@/lib/internal-auth": { verifyInternalSecret: () => true },
    "@/lib/billing-authorize": {
      authorizeUsage: async () => usageState.decision,
    },
    "@/lib/billing-meter": {
      reportUsage: async ({ amountUsd }) => {
        if (usageState.reportShouldThrow) {
          throw new Error("stripe meter down");
        }
        usageState.reportCalls.push(amountUsd);
        return { reported: true, units: Math.round(amountUsd * 1_000_000) };
      },
    },
    "@/lib/pricing-markup": {
      getOverageMarkup: () => 1.25,
    },
    "@/lib/ledger": {
      microsToUsd: (m) => Number(m) / 1_000_000,
      usdToMicros: (n) => BigInt(Math.round(n * 1_000_000)),
      markOverageMetered: async ({ idempotencyKey }) => {
        if (usageState.markShouldThrow) {
          throw new Error("db update failed");
        }
        usageState.markMeteredCalls.push(idempotencyKey);
        return { updated: true };
      },
    },
    "@/lib/ledger-usage": {
      debitLedgerUsage: async (params) => {
        usageState.debitParams = params;
        return usageState.debitResult;
      },
    },
    "@/lib/user": {
      getUserByWorkosId: async () => ({
        workosId: "u1",
        stripeCustomerId: "cus_1",
        monthlyOverageLimitMicros: null,
      }),
    },
    "@/lib/threshold-invoice": {
      maybeIssueThresholdInvoice: async (params) => {
        usageState.thresholdCalls.push(params);
        return {
          invoicedThresholds: [],
          invoiceIds: [],
          amountInvoicedUsd: 0,
        };
      },
    },
  },
);

describe("settings/overages route", () => {
  const activePro = {
    isActive: true,
    planSlug: "pro",
    subscriptionId: "sub_1",
  };

  beforeEach(() => {
    overagesState.setCalls = [];
    overagesState.limitCalls = [];
  });

  it("persists a spend limit when provided", async () => {
    overagesState.subscription = activePro;
    overagesState.ensured = true;
    const res = await overagesRoute.POST(
      jsonRequest({ enabled: true, monthlyLimitUsd: 25 }),
    );
    assert.equal(res.status, 200);
    assert.deepEqual(overagesState.limitCalls, [25_000_000n]);
    assert.equal(res.body.monthlyLimitUsd, 25);
  });

  it("clears the spend limit when passed null", async () => {
    overagesState.subscription = activePro;
    overagesState.ensured = true;
    const res = await overagesRoute.POST(
      jsonRequest({ enabled: true, monthlyLimitUsd: null }),
    );
    assert.equal(res.status, 200);
    assert.deepEqual(overagesState.limitCalls, [null]);
    assert.equal(res.body.monthlyLimitUsd, null);
  });

  it("rejects a negative spend limit", async () => {
    overagesState.subscription = activePro;
    overagesState.ensured = true;
    const res = await overagesRoute.POST(
      jsonRequest({ enabled: true, monthlyLimitUsd: -5 }),
    );
    assert.equal(res.status, 400);
    assert.deepEqual(overagesState.limitCalls, []);
  });

  it("does not persist when the overage item cannot be ensured", async () => {
    overagesState.subscription = activePro;
    overagesState.ensured = false;
    const res = await overagesRoute.POST(jsonRequest({ enabled: true }));
    assert.equal(res.status, 500);
    assert.deepEqual(overagesState.setCalls, []);
  });

  it("persists when the overage item is ensured", async () => {
    overagesState.subscription = activePro;
    overagesState.ensured = true;
    const res = await overagesRoute.POST(jsonRequest({ enabled: true }));
    assert.equal(res.status, 200);
    assert.deepEqual(overagesState.setCalls, [true]);
  });

  it("rejects enabling without an active subscription id", async () => {
    overagesState.subscription = {
      isActive: true,
      planSlug: "pro",
      subscriptionId: null,
    };
    overagesState.ensured = true;
    const res = await overagesRoute.POST(jsonRequest({ enabled: true }));
    assert.equal(res.status, 400);
    assert.deepEqual(overagesState.setCalls, []);
  });

  it("rejects enabling on a free plan", async () => {
    overagesState.subscription = {
      isActive: false,
      planSlug: "free",
      subscriptionId: null,
    };
    overagesState.ensured = true;
    const res = await overagesRoute.POST(jsonRequest({ enabled: true }));
    assert.equal(res.status, 400);
    assert.deepEqual(overagesState.setCalls, []);
  });

  it("persists disable without touching the overage item", async () => {
    overagesState.subscription = {
      isActive: false,
      planSlug: "free",
      subscriptionId: null,
    };
    overagesState.ensured = false;
    const res = await overagesRoute.POST(jsonRequest({ enabled: false }));
    assert.equal(res.status, 200);
    assert.deepEqual(overagesState.setCalls, [false]);
  });

  it("rejects a null JSON body with 400 instead of crashing", async () => {
    overagesState.subscription = activePro;
    overagesState.ensured = true;
    const res = await overagesRoute.POST(jsonRequest(null));
    assert.equal(res.status, 400);
    assert.deepEqual(overagesState.setCalls, []);
  });
});

describe("internal/billing/usage route", () => {
  beforeEach(() => {
    usageState.reportCalls = [];
    usageState.debitResult = null;
    usageState.debitParams = null;
    usageState.markMeteredCalls = [];
    usageState.reportShouldThrow = false;
    usageState.markShouldThrow = false;
    usageState.thresholdCalls = [];
  });

  it("returns no_account when the user has no Stripe customer", async () => {
    usageState.decision = {
      stripeCustomerId: null,
      balanceUsd: 0,
      creditMarkup: 1.25,
      overagesEnabled: false,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.2, idempotencyKey: "k3" }),
    );
    assert.equal(res.body.reason, "no_account");
    assert.deepEqual(usageState.reportCalls, []);
  });

  it("meters only the overage portion to Stripe", async () => {
    usageState.decision = {
      stripeCustomerId: "cus_1",
      balanceUsd: 0.125,
      creditMarkup: 1.25,
      overagesEnabled: true,
      cycleId: "sub_1:2025",
    };
    usageState.debitResult = {
      creditDebitMicros: 125000n,
      overageMicros: 150000n,
      overageBlockedMicros: 0n,
      balanceAfterMicros: 0n,
      applied: true,
      overageAlreadyMetered: false,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.2, idempotencyKey: "led1" }),
    );
    assert.equal(res.status, 200);
    assert.deepEqual(usageState.reportCalls, [0.15]);
    assert.deepEqual(usageState.markMeteredCalls, ["led1"]);
    assert.ok(Math.abs(res.body.overageUsd - 0.15) < 1e-9);
    assert.ok(Math.abs(res.body.creditUsd - 0.125) < 1e-9);
    assert.equal(res.body.balanceUsd, 0);
  });

  it("does not touch Stripe when fully covered by credits", async () => {
    usageState.decision = {
      stripeCustomerId: "cus_1",
      balanceUsd: 100,
      creditMarkup: 1.25,
      overagesEnabled: false,
      cycleId: "sub_1:2025",
    };
    usageState.debitResult = {
      creditDebitMicros: 125000n,
      overageMicros: 0n,
      overageBlockedMicros: 0n,
      balanceAfterMicros: 99875000n,
      applied: true,
      overageAlreadyMetered: false,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.1, idempotencyKey: "led2" }),
    );
    assert.equal(res.status, 200);
    assert.deepEqual(usageState.reportCalls, []);
    assert.equal(res.body.reported, false);
    assert.ok(Math.abs(res.body.billedUsd - 0.125) < 1e-9);
  });

  it("a replay of an ALREADY-metered overage does NOT re-meter to Stripe", async () => {
    usageState.decision = {
      stripeCustomerId: "cus_1",
      balanceUsd: 0.125,
      creditMarkup: 1.25,
      overagesEnabled: true,
      cycleId: "sub_1:2025",
    };
    usageState.debitResult = {
      creditDebitMicros: 125000n,
      overageMicros: 150000n,
      overageBlockedMicros: 0n,
      balanceAfterMicros: 0n,
      applied: false,
      // Prior attempt metered the overage and flagged the ledger entry.
      overageAlreadyMetered: true,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.2, idempotencyKey: "led1" }),
    );
    assert.equal(res.status, 200);
    assert.deepEqual(usageState.reportCalls, []);
    assert.deepEqual(usageState.markMeteredCalls, []);
    assert.equal(res.body.reported, true);
    assert.equal(res.body.applied, false);
    assert.ok(Math.abs(res.body.overageUsd - 0.15) < 1e-9);
    assert.ok(Math.abs(res.body.creditUsd - 0.125) < 1e-9);
  });

  it("a retry of a recorded-but-UNMETERED overage still meters it to Stripe", async () => {
    // Regression: a prior request committed the overage ledger entry but the
    // reportUsage call failed (500), leaving it unmetered. The retry replays
    // with applied:false; gating metering on `applied` alone would silently
    // drop the billable overage. It must re-meter because overageAlreadyMetered
    // is false, then flag the entry.
    usageState.decision = {
      stripeCustomerId: "cus_1",
      balanceUsd: 0.125,
      creditMarkup: 1.25,
      overagesEnabled: true,
      cycleId: "sub_1:2025",
    };
    usageState.debitResult = {
      creditDebitMicros: 125000n,
      overageMicros: 150000n,
      overageBlockedMicros: 0n,
      balanceAfterMicros: 0n,
      applied: false,
      overageAlreadyMetered: false,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.2, idempotencyKey: "led1" }),
    );
    assert.equal(res.status, 200);
    assert.deepEqual(usageState.reportCalls, [0.15]);
    assert.deepEqual(usageState.markMeteredCalls, ["led1"]);
    assert.equal(res.body.reported, true);
    assert.equal(res.body.applied, false);
  });

  it("returns 500 without flagging metered when reportUsage fails", async () => {
    // The failure path must NOT mark the entry metered, so a later retry
    // re-meters instead of dropping the overage.
    usageState.decision = {
      stripeCustomerId: "cus_1",
      balanceUsd: 0.125,
      creditMarkup: 1.25,
      overagesEnabled: true,
      cycleId: "sub_1:2025",
    };
    usageState.debitResult = {
      creditDebitMicros: 125000n,
      overageMicros: 150000n,
      overageBlockedMicros: 0n,
      balanceAfterMicros: 0n,
      applied: true,
      overageAlreadyMetered: false,
    };
    usageState.reportShouldThrow = true;
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.2, idempotencyKey: "led1" }),
    );
    assert.equal(res.status, 500);
    assert.deepEqual(usageState.markMeteredCalls, []);
  });

  it("returns 200 when metering succeeds but flagging the entry fails", async () => {
    // Regression (meter-flag race): the meter event is already accepted by
    // Stripe, so a failure to persist the `metered` flag must NOT return 500 —
    // a retry would replay with overageAlreadyMetered:false and double-meter.
    // The route retries the flag write and, on persistent failure, still
    // returns success.
    usageState.decision = {
      stripeCustomerId: "cus_1",
      balanceUsd: 0.125,
      creditMarkup: 1.25,
      overagesEnabled: true,
      cycleId: "sub_1:2025",
    };
    usageState.debitResult = {
      creditDebitMicros: 125000n,
      overageMicros: 150000n,
      overageBlockedMicros: 0n,
      balanceAfterMicros: 0n,
      applied: true,
      overageAlreadyMetered: false,
    };
    usageState.markShouldThrow = true;
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.2, idempotencyKey: "led1" }),
    );
    assert.equal(res.status, 200);
    // The overage WAS metered to Stripe exactly once.
    assert.deepEqual(usageState.reportCalls, [0.15]);
    assert.equal(res.body.reported, true);
  });

  it("forwards the spend limit and surfaces blocked overage", async () => {
    usageState.decision = {
      stripeCustomerId: "cus_1",
      balanceUsd: 0,
      creditMarkup: 1.25,
      overagesEnabled: true,
      overageLimitUsd: 10,
      cycleId: "sub_1:2025",
    };
    usageState.debitResult = {
      creditDebitMicros: 0n,
      overageMicros: 500000n,
      overageBlockedMicros: 250000n,
      balanceAfterMicros: 0n,
      applied: true,
      overageAlreadyMetered: false,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.6, idempotencyKey: "led3" }),
    );
    assert.equal(res.status, 200);
    assert.equal(usageState.debitParams.overageLimitMicros, 10_000_000n);
    assert.ok(Math.abs(res.body.overageUsd - 0.5) < 1e-9);
    assert.ok(Math.abs(res.body.overageBlockedUsd - 0.25) < 1e-9);
    assert.equal(res.body.overageLimitUsd, 10);
    assert.deepEqual(usageState.reportCalls, [0.5]);
    assert.deepEqual(usageState.markMeteredCalls, ["led3"]);
  });

  it("triggers a threshold-invoice check when overage is applied under a cap", async () => {
    usageState.decision = {
      stripeCustomerId: "cus_1",
      balanceUsd: 0,
      creditMarkup: 1.25,
      overagesEnabled: true,
      overageLimitUsd: 50,
      planSlug: "pro",
      cycleId: "sub_1:2025",
    };
    usageState.debitResult = {
      creditDebitMicros: 0n,
      overageMicros: 500000n,
      overageBlockedMicros: 0n,
      balanceAfterMicros: 0n,
      applied: true,
      overageAlreadyMetered: false,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.5, idempotencyKey: "led4" }),
    );
    assert.equal(res.status, 200);
    assert.equal(usageState.thresholdCalls.length, 1);
    assert.equal(usageState.thresholdCalls[0].planSlug, "pro");
    assert.equal(usageState.thresholdCalls[0].cycleId, "sub_1:2025");
  });

  it("does not trigger a threshold-invoice check when no cap is set", async () => {
    usageState.decision = {
      stripeCustomerId: "cus_1",
      balanceUsd: 0,
      creditMarkup: 1.25,
      overagesEnabled: true,
      overageLimitUsd: null,
      planSlug: "pro",
      cycleId: "sub_1:2025",
    };
    usageState.debitResult = {
      creditDebitMicros: 0n,
      overageMicros: 500000n,
      overageBlockedMicros: 0n,
      balanceAfterMicros: 0n,
      applied: true,
      overageAlreadyMetered: false,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.5, idempotencyKey: "led5" }),
    );
    assert.equal(res.status, 200);
    assert.equal(usageState.thresholdCalls.length, 0);
  });
});
