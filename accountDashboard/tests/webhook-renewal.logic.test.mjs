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

const PRO_PRICE = "price_pro";

const calls = {
  renewCycle: [],
  expireBalance: [],
  grantPlanCredits: [],
  linkStripeCustomer: [],
  resolveCheckoutIdentity: [],
  recordIdentityHashes: [],
  gateFreePlanGrant: [],
};

const eventState = { event: null };

function fakeStripe() {
  return {
    webhooks: {
      constructEventAsync: async () => eventState.event,
    },
    subscriptions: {
      retrieve: async () => ({
        id: "sub_1",
        items: {
          data: [{ price: { id: PRO_PRICE }, current_period_end: 1893456000 }],
        },
      }),
    },
  };
}

const route = loadTsModule("accountDashboard/app/api/stripe/webhook/route.ts", {
  "next/server": nextResponseMock(),
  "@/lib/stripe": { getStripe: async () => fakeStripe() },
  "@/lib/plans": {
    getPlanByStripePriceId: (id) =>
      id === PRO_PRICE
        ? { slug: "pro", name: "Pro", includedCredits: 20 }
        : null,
  },
  "@/lib/credits": {
    grantPlanCredits: async (p) => {
      calls.grantPlanCredits.push(p);
    },
  },
  "@/lib/promo-credits": {
    grantPromoCredits: async () => {},
    voidPromoGrant: async () => {},
  },
  "@/lib/paid-credits": {
    grantPaidCredits: async () => {},
    voidPaidGrant: async () => {},
  },
  "@/lib/ledger": {
    usdToMicros: (usd) => BigInt(Math.round(usd * 1_000_000)),
    renewCycle: async (p) => {
      calls.renewCycle.push(p);
      return { expiredMicros: 0n, grantedMicros: p.grantMicros };
    },
    expireBalance: async (p) => {
      calls.expireBalance.push(p);
      return { expiredMicros: 0n, applied: false };
    },
  },
  "@/lib/user": {
    linkStripeCustomer: async (workosId, customerId) => {
      calls.linkStripeCustomer.push([workosId, customerId]);
    },
  },
  "@/lib/anti-fraud": {
    resolveCheckoutIdentity: async () => {
      calls.resolveCheckoutIdentity.push(true);
      return { email: null, cardFingerprint: null };
    },
    computeIdentityHashes: () => [],
    recordIdentityHashes: async () => {
      calls.recordIdentityHashes.push(true);
    },
    gateFreePlanGrant: async (p) => {
      calls.gateFreePlanGrant.push(p);
      return {
        blocked: false,
        granted: true,
        alreadyDecided: false,
        matchedHashes: [],
      };
    },
  },
  "@/lib/stripe-webhook-events": {
    claimWebhookEvent: async () => "claimed",
    markWebhookEventProcessed: async () => {},
  },
});

function invoicePaidRequest() {
  return {
    headers: { get: (h) => (h === "stripe-signature" ? "sig" : null) },
    text: async () => "{}",
  };
}

describe("stripe webhook invoice.paid renewal wiring", () => {
  beforeEach(() => {
    calls.renewCycle = [];
    calls.expireBalance = [];
    calls.grantPlanCredits = [];
    calls.linkStripeCustomer = [];
    calls.resolveCheckoutIdentity = [];
    calls.recordIdentityHashes = [];
    calls.gateFreePlanGrant = [];
    process.env.STRIPE_WEBHOOK_SECRET = "whsec_test";
  });

  it("subscription_cycle renews atomically via renewCycle (no standalone expire)", async () => {
    eventState.event = {
      id: "evt_cycle",
      type: "invoice.paid",
      data: {
        object: {
          id: "inv_cycle",
          customer: "cus_1",
          billing_reason: "subscription_cycle",
          parent: {
            subscription_details: { subscription: "sub_1" },
          },
        },
      },
    };
    const res = await route.POST(invoicePaidRequest());
    assert.equal(res.status, 200);
    assert.equal(calls.renewCycle.length, 1);
    assert.equal(calls.expireBalance.length, 0);
    assert.equal(calls.grantPlanCredits.length, 0);

    const p = calls.renewCycle[0];
    assert.equal(p.stripeCustomerId, "cus_1");
    assert.equal(p.grantMicros, 20_000_000n);
    assert.equal(p.expireIdempotencyKey, "expire_inv_cycle");
    assert.equal(p.grantIdempotencyKey, "grant_plan_credits_inv_cycle");
  });

  it("subscription_create grants without expiring", async () => {
    eventState.event = {
      id: "evt_create",
      type: "invoice.paid",
      data: {
        object: {
          id: "inv_create",
          customer: "cus_2",
          billing_reason: "subscription_create",
          parent: {
            subscription_details: { subscription: "sub_1" },
          },
        },
      },
    };
    const res = await route.POST(invoicePaidRequest());
    assert.equal(res.status, 200);
    assert.equal(calls.renewCycle.length, 0);
    assert.equal(calls.expireBalance.length, 0);
    assert.equal(calls.grantPlanCredits.length, 1);
    assert.equal(
      calls.grantPlanCredits[0].idempotencyKey,
      "plan_credits_inv_create",
    );
  });

  it("links the customer on a subscription change without granting credits", async () => {
    eventState.event = {
      id: "evt_subscription",
      type: "customer.subscription.created",
      data: {
        object: {
          id: "sub_1",
          customer: "cus_1",
          status: "active",
          metadata: { workos_id: "user_1" },
          items: {
            data: [
              {
                price: { id: PRO_PRICE },
                current_period_end: 1893456000,
              },
            ],
          },
        },
      },
    };

    const res = await route.POST(invoicePaidRequest());
    assert.equal(res.status, 200);
    assert.deepEqual(calls.linkStripeCustomer, [["user_1", "cus_1"]]);
    assert.equal(calls.renewCycle.length, 0);
    assert.equal(calls.grantPlanCredits.length, 0);
  });

  it("ignores a plain invoice.paid with no grant billing reason", async () => {
    eventState.event = {
      id: "evt_plain_paid",
      type: "invoice.paid",
      data: {
        object: {
          id: "in_plain",
          customer: "cus_1",
          billing_reason: "manual",
          metadata: {},
        },
      },
    };
    const res = await route.POST(invoicePaidRequest());
    assert.equal(res.status, 200);
    assert.equal(calls.renewCycle.length, 0);
    assert.equal(calls.grantPlanCredits.length, 0);
  });
});
