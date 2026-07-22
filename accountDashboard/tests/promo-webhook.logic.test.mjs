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

const calls = {
  grantPromoCredits: [],
  voidPromoGrant: [],
  grantPaidCredits: [],
  voidPaidGrant: [],
  linkStripeCustomer: [],
};

const eventState = { event: null };

function fakeStripe() {
  return {
    webhooks: {
      constructEventAsync: async () => eventState.event,
    },
    customers: {
      retrieve: async () => ({
        id: "cus_promoCUSTOMER1",
        metadata: { workos_id: "user_promo" },
      }),
    },
  };
}

const route = loadTsModule("accountDashboard/app/api/stripe/webhook/route.ts", {
  "next/server": nextResponseMock(),
  "@/lib/stripe": { getStripe: async () => fakeStripe() },
  "@/lib/plans": { getPlanByStripePriceId: () => null },
  "@/lib/credits": { grantPlanCredits: async () => {} },
  "@/lib/promo-credits": {
    grantPromoCredits: async (p) => {
      calls.grantPromoCredits.push(p);
    },
    voidPromoGrant: async (p) => {
      calls.voidPromoGrant.push(p);
    },
  },
  "@/lib/paid-credits": {
    grantPaidCredits: async (p) => {
      calls.grantPaidCredits.push(p);
    },
    voidPaidGrant: async (p) => {
      calls.voidPaidGrant.push(p);
    },
  },
  "@/lib/ledger": {
    usdToMicros: (usd) => BigInt(Math.round(usd * 1_000_000)),
    renewCycle: async () => ({ expiredMicros: 0n, grantedMicros: 0n }),
    expireBalance: async () => ({ expiredMicros: 0n, applied: false }),
  },
  "@/lib/user": {
    linkStripeCustomer: async (workosId, customerId) => {
      calls.linkStripeCustomer.push([workosId, customerId]);
    },
  },
  "@/lib/anti-fraud": {
    resolveCheckoutIdentity: async () => ({
      email: null,
      cardFingerprint: null,
    }),
    computeIdentityHashes: () => [],
    recordIdentityHashes: async () => {},
    gateFreePlanGrant: async () => ({
      blocked: false,
      granted: true,
      alreadyDecided: false,
      matchedHashes: [],
    }),
  },
  "@/lib/stripe-webhook-events": {
    claimWebhookEvent: async () => "process",
    markWebhookEventProcessed: async () => {},
  },
});

function request() {
  return {
    headers: { get: (h) => (h === "stripe-signature" ? "sig" : null) },
    text: async () => "{}",
  };
}

function creditGrantEvent(type, grant) {
  return { id: `evt_${type}_${grant.id}`, type, data: { object: grant } };
}

const EXPIRES_AT = 1893456000;

describe("stripe webhook billing.credit_grant wiring", () => {
  beforeEach(() => {
    calls.grantPromoCredits = [];
    calls.voidPromoGrant = [];
    calls.grantPaidCredits = [];
    calls.voidPaidGrant = [];
    calls.linkStripeCustomer = [];
    process.env.STRIPE_WEBHOOK_SECRET = "whsec_test";
  });

  it("mirrors a promotional monetary usd grant and links the customer", async () => {
    eventState.event = creditGrantEvent("billing.credit_grant.created", {
      id: "credgr_ABCDEF",
      customer: "cus_promoCUSTOMER1",
      category: "promotional",
      amount: { type: "monetary", monetary: { value: 1000, currency: "usd" } },
      expires_at: EXPIRES_AT,
      voided_at: null,
      name: "Demo credits",
    });
    const res = await route.POST(request());
    assert.equal(res.status, 200);
    assert.equal(calls.grantPromoCredits.length, 1);
    const p = calls.grantPromoCredits[0];
    assert.equal(p.stripeCustomerId, "cus_promoCUSTOMER1");
    assert.equal(p.creditGrantId, "credgr_ABCDEF");
    assert.equal(p.amountMicros, 10_000_000n);
    assert.equal(p.expiresAt.getTime(), EXPIRES_AT * 1000);
    assert.deepEqual(calls.linkStripeCustomer, [
      ["user_promo", "cus_promoCUSTOMER1"],
    ]);
  });

  it("mirrors a paid monetary usd grant with expiry", async () => {
    eventState.event = creditGrantEvent("billing.credit_grant.created", {
      id: "credgr_PAID01",
      customer: "cus_promoCUSTOMER1",
      category: "paid",
      amount: { type: "monetary", monetary: { value: 1000, currency: "usd" } },
      expires_at: EXPIRES_AT,
      voided_at: null,
      name: "Paid credits",
    });
    const res = await route.POST(request());
    assert.equal(res.status, 200);
    assert.equal(calls.grantPromoCredits.length, 0);
    assert.equal(calls.grantPaidCredits.length, 1);
    const p = calls.grantPaidCredits[0];
    assert.equal(p.stripeCustomerId, "cus_promoCUSTOMER1");
    assert.equal(p.creditGrantId, "credgr_PAID01");
    assert.equal(p.amountMicros, 10_000_000n);
    assert.equal(p.expiresAt.getTime(), EXPIRES_AT * 1000);
  });

  it("voids a paid grant when it is voided", async () => {
    eventState.event = creditGrantEvent("billing.credit_grant.updated", {
      id: "credgr_PAIDVOID",
      customer: "cus_promoCUSTOMER1",
      category: "paid",
      amount: { type: "monetary", monetary: { value: 1000, currency: "usd" } },
      expires_at: EXPIRES_AT,
      voided_at: 1893450000,
    });
    const res = await route.POST(request());
    assert.equal(res.status, 200);
    assert.equal(calls.voidPaidGrant.length, 1);
    assert.equal(calls.voidPaidGrant[0].creditGrantId, "credgr_PAIDVOID");
    assert.equal(calls.voidPromoGrant.length, 0);
    assert.equal(calls.grantPaidCredits.length, 0);
  });

  it("ignores an unsupported grant category", async () => {
    eventState.event = creditGrantEvent("billing.credit_grant.created", {
      id: "credgr_OTHER1",
      customer: "cus_promoCUSTOMER1",
      category: "unspecified",
      amount: { type: "monetary", monetary: { value: 1000, currency: "usd" } },
      expires_at: EXPIRES_AT,
      voided_at: null,
    });
    const res = await route.POST(request());
    assert.equal(res.status, 200);
    assert.equal(calls.grantPromoCredits.length, 0);
    assert.equal(calls.grantPaidCredits.length, 0);
  });

  it("ignores a non-usd promotional grant", async () => {
    eventState.event = creditGrantEvent("billing.credit_grant.created", {
      id: "credgr_EUR001",
      customer: "cus_promoCUSTOMER1",
      category: "promotional",
      amount: { type: "monetary", monetary: { value: 1000, currency: "eur" } },
      expires_at: EXPIRES_AT,
      voided_at: null,
    });
    const res = await route.POST(request());
    assert.equal(res.status, 200);
    assert.equal(calls.grantPromoCredits.length, 0);
  });

  it("mirrors a grant with no expiry as a non-expiring lot", async () => {
    eventState.event = creditGrantEvent("billing.credit_grant.created", {
      id: "credgr_NOEXP",
      customer: "cus_promoCUSTOMER1",
      category: "promotional",
      amount: { type: "monetary", monetary: { value: 500, currency: "usd" } },
      expires_at: null,
      voided_at: null,
    });
    const res = await route.POST(request());
    assert.equal(res.status, 200);
    assert.equal(calls.grantPromoCredits.length, 1);
    assert.equal(calls.grantPromoCredits[0].expiresAt, null);
    assert.equal(calls.grantPromoCredits[0].amountMicros, 5_000_000n);
  });

  it("expires the lot when a promotional grant is voided", async () => {
    eventState.event = creditGrantEvent("billing.credit_grant.updated", {
      id: "credgr_VOID01",
      customer: "cus_promoCUSTOMER1",
      category: "promotional",
      amount: { type: "monetary", monetary: { value: 1000, currency: "usd" } },
      expires_at: EXPIRES_AT,
      voided_at: 1893450000,
    });
    const res = await route.POST(request());
    assert.equal(res.status, 200);
    assert.equal(calls.voidPromoGrant.length, 1);
    assert.equal(calls.voidPromoGrant[0].creditGrantId, "credgr_VOID01");
    assert.equal(calls.grantPromoCredits.length, 0);
  });

  it("does not void a grant update that is not voided", async () => {
    eventState.event = creditGrantEvent("billing.credit_grant.updated", {
      id: "credgr_LIVE01",
      customer: "cus_promoCUSTOMER1",
      category: "promotional",
      amount: { type: "monetary", monetary: { value: 1000, currency: "usd" } },
      expires_at: EXPIRES_AT,
      voided_at: null,
    });
    const res = await route.POST(request());
    assert.equal(res.status, 200);
    assert.equal(calls.voidPromoGrant.length, 0);
  });

  it("expires the lot when a promotional grant reaches its expiry", async () => {
    eventState.event = creditGrantEvent("billing.credit_grant.updated", {
      id: "credgr_EXP01",
      customer: "cus_promoCUSTOMER1",
      category: "promotional",
      amount: { type: "monetary", monetary: { value: 1000, currency: "usd" } },
      expires_at: 1000,
      voided_at: null,
    });
    const res = await route.POST(request());
    assert.equal(res.status, 200);
    assert.equal(calls.voidPromoGrant.length, 1);
    assert.equal(calls.voidPromoGrant[0].creditGrantId, "credgr_EXP01");
    assert.equal(calls.voidPromoGrant[0].metadata.reason, "expired");
    assert.equal(calls.grantPromoCredits.length, 0);
  });

  it("expires the lot when a paid grant is expired via the api", async () => {
    eventState.event = creditGrantEvent("billing.credit_grant.updated", {
      id: "credgr_PAIDEXP",
      customer: "cus_promoCUSTOMER1",
      category: "paid",
      amount: { type: "monetary", monetary: { value: 1000, currency: "usd" } },
      expires_at: 1000,
      voided_at: null,
    });
    const res = await route.POST(request());
    assert.equal(res.status, 200);
    assert.equal(calls.voidPaidGrant.length, 1);
    assert.equal(calls.voidPaidGrant[0].creditGrantId, "credgr_PAIDEXP");
    assert.equal(calls.voidPaidGrant[0].metadata.reason, "expired");
    assert.equal(calls.voidPromoGrant.length, 0);
  });
});
