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

const overagesState = { subscription: null, ensured: false, setCalls: [] };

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
    },
    "@/lib/subscription": {
      getSubscriptionState: async () => overagesState.subscription,
    },
    "@/lib/overage-item": {
      ensureOverageItem: async () => overagesState.ensured,
    },
  },
);

const usageState = { decision: null, reportCalls: [], ledgerEnabled: false, debitResult: null };

const usageRoute = loadTsModule(
  "accountDashboard/app/api/internal/billing/usage/route.ts",
  {
    "next/server": nextResponseMock(),
    "@/lib/internal-auth": { verifyInternalSecret: () => true },
    "@/lib/billing-authorize": {
      authorizeUsage: async () => usageState.decision,
    },
    "@/lib/credits": { getCreditBalance: async () => 0 },
    "@/lib/billing-meter": {
      reportUsage: async ({ amountUsd }) => {
        usageState.reportCalls.push(amountUsd);
        return { reported: true, units: Math.round(amountUsd * 1_000_000) };
      },
    },
    "@/lib/ledger": {
      isLedgerEnabled: () => usageState.ledgerEnabled,
      microsToUsd: (m) => Number(m) / 1_000_000,
    },
    "@/lib/ledger-usage": {
      debitLedgerUsage: async () => usageState.debitResult,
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
    usageState.ledgerEnabled = false;
    usageState.debitResult = null;
  });

  it("clamps billed usage to the balance when overages are disabled", async () => {
    usageState.decision = {
      stripeCustomerId: "cus_1",
      balanceUsd: 0.125,
      creditMarkup: 1.25,
      overagesEnabled: false,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.2, idempotencyKey: "k1" }),
    );
    assert.equal(res.status, 200);
    assert.equal(usageState.reportCalls.length, 1);
    assert.ok(Math.abs(usageState.reportCalls[0] - 0.125) < 1e-9);
    assert.ok(Math.abs(res.body.billedUsd - 0.125) < 1e-9);
  });

  it("bills the overage split when overages are enabled", async () => {
    usageState.decision = {
      stripeCustomerId: "cus_1",
      balanceUsd: 0.125,
      creditMarkup: 1.25,
      overagesEnabled: true,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.2, idempotencyKey: "k2" }),
    );
    assert.equal(res.status, 200);
    assert.ok(Math.abs(usageState.reportCalls[0] - 0.275) < 1e-9);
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

  it("ledger path: meters only the overage portion to Stripe", async () => {
    usageState.ledgerEnabled = true;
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
      balanceAfterMicros: 0n,
      applied: true,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.2, idempotencyKey: "led1" }),
    );
    assert.equal(res.status, 200);
    // Only the $0.15 overage is metered; the $0.125 in-plan spend never hits Stripe.
    assert.deepEqual(usageState.reportCalls, [0.15]);
    assert.ok(Math.abs(res.body.overageUsd - 0.15) < 1e-9);
    assert.ok(Math.abs(res.body.creditUsd - 0.125) < 1e-9);
    assert.equal(res.body.balanceUsd, 0);
  });

  it("ledger path: does not touch Stripe when fully covered by credits", async () => {
    usageState.ledgerEnabled = true;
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
      balanceAfterMicros: 99875000n,
      applied: true,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.1, idempotencyKey: "led2" }),
    );
    assert.equal(res.status, 200);
    assert.deepEqual(usageState.reportCalls, []);
    assert.equal(res.body.reported, false);
    assert.ok(Math.abs(res.body.billedUsd - 0.125) < 1e-9);
  });

  it("ledger path: an idempotent replay does NOT re-meter the overage to Stripe", async () => {
    usageState.ledgerEnabled = true;
    usageState.decision = {
      stripeCustomerId: "cus_1",
      balanceUsd: 0.125,
      creditMarkup: 1.25,
      overagesEnabled: true,
      cycleId: "sub_1:2025",
    };
    // A late duplicate: debitUsage returns the previously-recorded split with
    // applied:false. The original call already metered this overage to Stripe;
    // re-metering here would double-charge (Stripe identifier dedup is only a
    // rolling window), so reportUsage must NOT be called.
    usageState.debitResult = {
      creditDebitMicros: 125000n,
      overageMicros: 150000n,
      balanceAfterMicros: 0n,
      applied: false,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.2, idempotencyKey: "led1" }),
    );
    assert.equal(res.status, 200);
    assert.deepEqual(usageState.reportCalls, []);
    assert.equal(res.body.reported, false);
    assert.equal(res.body.applied, false);
    // The stored split is still reported back to the caller.
    assert.ok(Math.abs(res.body.overageUsd - 0.15) < 1e-9);
    assert.ok(Math.abs(res.body.creditUsd - 0.125) < 1e-9);
  });
});
