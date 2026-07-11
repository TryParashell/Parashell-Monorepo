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

const usageState = { decision: null, reportCalls: [] };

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
});
