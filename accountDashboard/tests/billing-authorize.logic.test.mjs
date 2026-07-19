import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const state = {
  user: null,
  subscription: null,
  balanceUsd: 0,
  overageMicros: 0n,
  hasOpenSettlement: false,
};

const authorize = loadTsModule("accountDashboard/lib/billing-authorize.ts", {
  "@/lib/user": {
    getUserByWorkosId: async () => state.user,
  },
  "@/lib/subscription": {
    getSubscriptionState: async () => state.subscription,
    cycleIdFor: (subscription) =>
      subscription.subscriptionId
        ? `${subscription.subscriptionId}:cycle`
        : null,
  },
  "@/lib/credits": {
    getCreditBalance: async () => state.balanceUsd,
  },
  "@/lib/plans": {
    getPlanBySlug: (slug) => ({ slug, name: slug }),
    planAllowsOverages: (slug) => slug !== "free",
  },
  "@/lib/pricing-markup": {
    getCreditMarkup: () => 1.25,
  },
  "@/lib/ledger": {
    getUnsettledOverageMicros: async () => state.overageMicros,
    microsToUsd: (micros) => Number(micros) / 1_000_000,
  },
  "@/lib/overage-settlements": {
    hasOpenSettlement: async () => state.hasOpenSettlement,
  },
});

function subscription(overrides = {}) {
  return {
    planSlug: "pro",
    status: "active",
    isActive: true,
    currentPeriodEnd: null,
    cancelAtPeriodEnd: false,
    subscriptionId: "sub_1",
    ...overrides,
  };
}

describe("billing authorization overage and delinquency controls", () => {
  beforeEach(() => {
    state.user = {
      stripeCustomerId: "cus_1",
      overagesEnabled: true,
      monthlyOverageLimitMicros: null,
    };
    state.subscription = subscription();
    state.balanceUsd = 0;
    state.overageMicros = 0n;
    state.hasOpenSettlement = false;
  });

  it("applies the hidden plan cap when no personal limit is configured", async () => {
    const decision = await authorize.authorizeUsage("user_1");
    assert.equal(decision.allowed, true);
    assert.equal(decision.overagesEnabled, true);
    assert.equal(decision.overageLimitUsd, 50);
  });

  it("uses a lower personal spend limit", async () => {
    state.user.monthlyOverageLimitMicros = 12_000_000n;
    const decision = await authorize.authorizeUsage("user_1");
    assert.equal(decision.overageLimitUsd, 12);
  });

  it("clamps a personal limit above the plan hard cap", async () => {
    state.subscription = subscription({ planSlug: "power" });
    state.user.monthlyOverageLimitMicros = 999_000_000n;
    const decision = await authorize.authorizeUsage("user_1");
    assert.equal(decision.overageLimitUsd, 150);
  });

  it("stops overage at the hard cap", async () => {
    state.overageMicros = 50_000_000n;
    const decision = await authorize.authorizeUsage("user_1");
    assert.equal(decision.allowed, false);
    assert.equal(decision.overagesEnabled, false);
    assert.equal(decision.reason, "spend_limit");
  });

  it("stops new overage while a threshold invoice is past due", async () => {
    state.subscription = subscription({ status: "past_due", isActive: false });
    const decision = await authorize.authorizeUsage("user_1");
    assert.equal(decision.allowed, false);
    assert.equal(decision.overagesEnabled, false);
    assert.equal(decision.reason, "delinquent");
  });

  it("keeps already-paid credits usable during Stripe retries", async () => {
    state.subscription = subscription({ status: "past_due", isActive: false });
    state.balanceUsd = 3;
    const decision = await authorize.authorizeUsage("user_1");
    assert.equal(decision.allowed, true);
    assert.equal(decision.reason, "credits");
    assert.equal(decision.overagesEnabled, false);
  });

  it("revokes token access after Stripe marks the account unpaid", async () => {
    state.subscription = subscription({ status: "unpaid", isActive: false });
    state.balanceUsd = 3;
    const decision = await authorize.authorizeUsage("user_1");
    assert.equal(decision.allowed, false);
    assert.equal(decision.reason, "delinquent");
  });

  it("blocks all usage while an overage settlement invoice is outstanding", async () => {
    state.hasOpenSettlement = true;
    state.balanceUsd = 100;
    const decision = await authorize.authorizeUsage("user_1");
    assert.equal(decision.allowed, false);
    assert.equal(decision.reason, "settlement_due");
  });

  it("resumes usage once the settlement invoice clears", async () => {
    state.hasOpenSettlement = false;
    state.balanceUsd = 100;
    const decision = await authorize.authorizeUsage("user_1");
    assert.equal(decision.allowed, true);
    assert.equal(decision.reason, "credits");
  });
});
