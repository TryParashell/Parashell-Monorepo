import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const PRO_PRICE = "price_pro";

const state = {
  pages: [],
};

function fakeStripe() {
  return {
    subscriptions: {
      list() {
        const all = state.pages.flat();
        return {
          data: state.pages[0] ?? [],
          async *[Symbol.asyncIterator]() {
            for (const sub of all) {
              yield sub;
            }
          },
        };
      },
    },
  };
}

const subscription = loadTsModule("accountDashboard/lib/subscription.ts", {
  "@/lib/stripe": { getStripe: async () => fakeStripe() },
  "@/lib/plans": {
    getPlanByStripePriceId: (id) =>
      id === PRO_PRICE ? { slug: "pro", name: "Pro", includedCredits: 20 } : null,
  },
});

function sub(overrides) {
  return {
    id: "sub_x",
    status: "canceled",
    created: 0,
    cancel_at_period_end: false,
    items: { data: [{ price: { id: PRO_PRICE }, current_period_end: 1893456000 }] },
    ...overrides,
  };
}

describe("getSubscriptionState", () => {
  beforeEach(() => {
    state.pages = [];
  });

  it("returns the free state for a null customer without calling Stripe", async () => {
    const res = await subscription.getSubscriptionState(null);
    assert.equal(res.planSlug, "free");
    assert.equal(res.isActive, false);
    assert.equal(res.subscriptionId, null);
  });

  it("finds the active subscription even when it is not on the first page", async () => {
    // A long churn history: 100 canceled records fill the first page, and the
    // one active subscription only appears on a later page. Reading a single
    // page would miss it and mis-report the customer as free.
    const firstPage = Array.from({ length: 100 }, (_, i) =>
      sub({ id: `sub_canceled_${i}`, status: "canceled", created: i }),
    );
    const activeSub = sub({
      id: "sub_active",
      status: "active",
      created: 200,
    });
    state.pages = [firstPage, [activeSub]];

    const res = await subscription.getSubscriptionState("cus_paged");

    assert.equal(res.subscriptionId, "sub_active");
    assert.equal(res.status, "active");
    assert.equal(res.isActive, true);
    assert.equal(res.planSlug, "pro");
  });

  it("prefers an active subscription over a past_due one", async () => {
    state.pages = [
      [
        sub({ id: "sub_pastdue", status: "past_due", created: 300 }),
        sub({ id: "sub_active", status: "active", created: 100 }),
      ],
    ];

    const res = await subscription.getSubscriptionState("cus_1");

    assert.equal(res.subscriptionId, "sub_active");
    assert.equal(res.isActive, true);
  });

  it("ignores canceled and incomplete_expired subscriptions", async () => {
    state.pages = [
      [
        sub({ id: "sub_canceled", status: "canceled", created: 100 }),
        sub({ id: "sub_expired", status: "incomplete_expired", created: 200 }),
      ],
    ];

    const res = await subscription.getSubscriptionState("cus_1");

    assert.equal(res.planSlug, "free");
    assert.equal(res.subscriptionId, null);
  });
});
