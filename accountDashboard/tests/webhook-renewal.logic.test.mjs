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
  ensureOverageItem: [],
  recordOverageSettlement: [],
  markSettlement: [],
  meterIdentifiers: [],
  canceledMeterEvents: [],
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
  "@/lib/ledger": {
    usdToMicros: (usd) => BigInt(Math.round(usd * 1_000_000)),
    microsToUsd: (m) => Number(m) / 1_000_000,
    renewCycle: async (p) => {
      calls.renewCycle.push(p);
      return { expiredMicros: 0n, grantedMicros: p.grantMicros };
    },
    expireBalance: async (p) => {
      calls.expireBalance.push(p);
      return { expiredMicros: 0n, applied: false };
    },
    recordOverageSettlement: async (p) => {
      calls.recordOverageSettlement.push(p);
      return { inserted: true };
    },
    getMeteredOverageIdentifiers: async () => calls.meterIdentifiers,
  },
  "@/lib/billing-meter": {
    cancelMeterEvents: async (ids) => {
      calls.canceledMeterEvents.push(ids);
    },
  },
  "@/lib/user": {
    linkStripeCustomer: async () => {},
    getUserByStripeCustomerId: async () => ({
      stripeCustomerId: "cus_1",
      monthlyOverageLimitMicros: null,
    }),
  },
  "@/lib/overage-settlement": {
    OVERAGE_SETTLEMENT_FLAG: "parashell_overage_settlement",
  },
  "@/lib/overage-settlements": {
    markSettlementStatus: async (id, status) => {
      calls.markSettlement.push([id, status]);
    },
  },
  "@/lib/stripe-webhook-events": {
    claimWebhookEvent: async () => "claimed",
    markWebhookEventProcessed: async () => {},
  },
  "@/lib/overage-item": {
    ensureOverageItem: async (...args) => {
      calls.ensureOverageItem.push(args);
      return true;
    },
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
    calls.ensureOverageItem = [];
    calls.recordOverageSettlement = [];
    calls.markSettlement = [];
    calls.meterIdentifiers = ["led1", "led2"];
    calls.canceledMeterEvents = [];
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

  it("configures the paid plan threshold on subscription changes", async () => {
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
    assert.deepEqual(calls.ensureOverageItem, [["sub_1", "pro", null]]);
  });

  it("records and clears an overage settlement when its invoice is paid", async () => {
    eventState.event = {
      id: "evt_settle_paid",
      type: "invoice.paid",
      data: {
        object: {
          id: "in_settle_1",
          customer: "cus_1",
          billing_reason: "manual",
          metadata: {
            parashell_overage_settlement: "true",
            settle_overage_micros: "7000000",
            cycle_id: "sub_1:2026",
          },
        },
      },
    };
    const res = await route.POST(invoicePaidRequest());
    assert.equal(res.status, 200);
    assert.equal(calls.recordOverageSettlement.length, 1);
    assert.equal(calls.recordOverageSettlement[0].settledMicros, 7_000_000n);
    assert.equal(calls.recordOverageSettlement[0].cycleId, "sub_1:2026");
    assert.equal(
      calls.recordOverageSettlement[0].idempotencyKey,
      "overage_settle_in_settle_1",
    );
    assert.deepEqual(calls.markSettlement, [["in_settle_1", "paid"]]);
    assert.deepEqual(calls.canceledMeterEvents, [["led1", "led2"]]);
    assert.equal(calls.renewCycle.length, 0);
    assert.equal(calls.grantPlanCredits.length, 0);
  });

  it("ignores an invoice.paid without the settlement flag", async () => {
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
    assert.equal(calls.recordOverageSettlement.length, 0);
    assert.equal(calls.markSettlement.length, 0);
  });

  it("marks the settlement voided when its invoice is voided", async () => {
    eventState.event = {
      id: "evt_settle_void",
      type: "invoice.voided",
      data: {
        object: {
          id: "in_settle_1",
          customer: "cus_1",
          metadata: { parashell_overage_settlement: "true" },
        },
      },
    };
    const res = await route.POST(invoicePaidRequest());
    assert.equal(res.status, 200);
    assert.deepEqual(calls.markSettlement, [["in_settle_1", "voided"]]);
    assert.equal(calls.recordOverageSettlement.length, 0);
  });
});
