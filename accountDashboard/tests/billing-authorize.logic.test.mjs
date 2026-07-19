import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const state = {
  user: null,
  subscription: null,
  balanceUsd: 0,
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
  },
  "@/lib/pricing-markup": {
    getCreditMarkup: () => 1.25,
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

describe("billing authorization credit and delinquency controls", () => {
  beforeEach(() => {
    state.user = {
      stripeCustomerId: "cus_1",
    };
    state.subscription = subscription();
    state.balanceUsd = 0;
  });

  it("allows usage while credits remain", async () => {
    state.balanceUsd = 5;
    const decision = await authorize.authorizeUsage("user_1");
    assert.equal(decision.allowed, true);
    assert.equal(decision.reason, "credits");
    assert.equal(decision.creditMarkup, 1.25);
  });

  it("denies usage when credits are exhausted", async () => {
    state.balanceUsd = 0;
    const decision = await authorize.authorizeUsage("user_1");
    assert.equal(decision.allowed, false);
    assert.equal(decision.reason, "exhausted");
  });

  it("keeps already-paid credits usable during Stripe retries", async () => {
    state.subscription = subscription({ status: "past_due", isActive: false });
    state.balanceUsd = 3;
    const decision = await authorize.authorizeUsage("user_1");
    assert.equal(decision.allowed, true);
    assert.equal(decision.reason, "credits");
  });

  it("denies with delinquent when past due and out of credits", async () => {
    state.subscription = subscription({ status: "past_due", isActive: false });
    state.balanceUsd = 0;
    const decision = await authorize.authorizeUsage("user_1");
    assert.equal(decision.allowed, false);
    assert.equal(decision.reason, "delinquent");
  });

  it("revokes token access after Stripe marks the account unpaid", async () => {
    state.subscription = subscription({ status: "unpaid", isActive: false });
    state.balanceUsd = 3;
    const decision = await authorize.authorizeUsage("user_1");
    assert.equal(decision.allowed, false);
    assert.equal(decision.reason, "delinquent");
  });

  it("reports no_account when the user has no Stripe customer", async () => {
    state.user = { stripeCustomerId: null };
    state.balanceUsd = 0;
    const decision = await authorize.authorizeUsage("user_1");
    assert.equal(decision.allowed, false);
    assert.equal(decision.reason, "no_account");
    assert.equal(decision.stripeCustomerId, null);
  });
});
