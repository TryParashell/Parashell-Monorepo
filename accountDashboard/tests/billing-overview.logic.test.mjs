import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const state = {
  pendingInvoiceItems: [],
  previewCalls: [],
  invoiceItemListCalls: [],
  previewResult: null,
  previewError: null,
};

function stripeInvalidRequestError(message, code) {
  const err = new Error(message);
  err.type = "StripeInvalidRequestError";
  if (code) {
    err.code = code;
  }
  return err;
}

function fakeStripe() {
  return {
    invoiceItems: {
      async list(params) {
        state.invoiceItemListCalls.push(params);
        return { data: state.pendingInvoiceItems };
      },
    },
    invoices: {
      async createPreview(params) {
        state.previewCalls.push(params);
        if (state.previewError) {
          throw state.previewError;
        }
        return state.previewResult;
      },
    },
  };
}

const billingOverview = loadTsModule(
  "accountDashboard/lib/billing-overview.ts",
  {
    "@/lib/stripe": { getStripe: async () => fakeStripe() },
    "@/lib/credits": { getCreditBalance: async () => 12.5 },
    "@/lib/subscription": {
      getSubscriptionState: async () => activeSubscription(),
    },
  },
);

function activeSubscription(overrides = {}) {
  return {
    planSlug: "pro",
    status: "active",
    isActive: true,
    currentPeriodEnd: new Date("2030-01-01T00:00:00.000Z"),
    cancelAtPeriodEnd: false,
    subscriptionId: "sub_active",
    ...overrides,
  };
}

function freeSubscription() {
  return {
    planSlug: "free",
    status: null,
    isActive: false,
    currentPeriodEnd: null,
    cancelAtPeriodEnd: false,
    subscriptionId: null,
  };
}

function previewInvoice() {
  return {
    amount_due: 2500,
    subtotal: 2500,
    total: 2500,
    currency: "usd",
    period_end: 1893456000,
    lines: {
      data: [{ id: "il_1", description: "Pro plan", amount: 2500 }],
    },
  };
}

describe("getUpcomingInvoice", () => {
  beforeEach(() => {
    state.pendingInvoiceItems = [];
    state.previewCalls = [];
    state.invoiceItemListCalls = [];
    state.previewResult = previewInvoice();
    state.previewError = null;
  });

  it("scopes the preview to the active subscription", async () => {
    const invoice = await billingOverview.getUpcomingInvoice(
      "cus_Ux92Y3zIudpXf6",
      activeSubscription(),
    );

    assert.deepEqual(state.previewCalls, [
      { customer: "cus_Ux92Y3zIudpXf6", subscription: "sub_active" },
    ]);
    assert.equal(state.invoiceItemListCalls.length, 0);
    assert.equal(invoice.amountDueUsd, 25);
    assert.equal(invoice.currency, "USD");
    assert.equal(invoice.lines.length, 1);
    assert.equal(invoice.periodEnd.getTime(), 1893456000 * 1000);
  });

  it("skips the preview entirely with no subscription and no pending items", async () => {
    const invoice = await billingOverview.getUpcomingInvoice(
      "cus_Ux92Y3zIudpXf6",
      freeSubscription(),
    );

    assert.equal(invoice, null);
    assert.equal(state.previewCalls.length, 0);
    assert.deepEqual(state.invoiceItemListCalls, [
      { customer: "cus_Ux92Y3zIudpXf6", pending: true, limit: 1 },
    ]);
  });

  it("previews customer-scoped usage when pending invoice items exist", async () => {
    state.pendingInvoiceItems = [{ id: "ii_1" }];

    const invoice = await billingOverview.getUpcomingInvoice(
      "cus_Ux92Y3zIudpXf6",
      freeSubscription(),
    );

    assert.deepEqual(state.previewCalls, [{ customer: "cus_Ux92Y3zIudpXf6" }]);
    assert.equal(invoice.totalUsd, 25);
  });

  it("ignores an incomplete subscription and falls back to the customer scope", async () => {
    state.pendingInvoiceItems = [{ id: "ii_1" }];

    await billingOverview.getUpcomingInvoice(
      "cus_Ux92Y3zIudpXf6",
      activeSubscription({ status: "incomplete", isActive: false }),
    );

    assert.deepEqual(state.previewCalls, [{ customer: "cus_Ux92Y3zIudpXf6" }]);
  });

  it("returns null without logging for the missing-scope Stripe error", async () => {
    state.pendingInvoiceItems = [{ id: "ii_1" }];
    state.previewError = stripeInvalidRequestError(
      "You must provide at least one of: `subscription`, `schedule`, `subscription_details.items`, `schedule_details.phases`, `invoice_items`.",
    );

    const invoice = await billingOverview.getUpcomingInvoice(
      "cus_Ux92Y3zIudpXf6",
      freeSubscription(),
    );

    assert.equal(invoice, null);
  });

  it("returns null for invoice_upcoming_none", async () => {
    state.pendingInvoiceItems = [{ id: "ii_1" }];
    state.previewError = stripeInvalidRequestError(
      "There is no upcoming invoice on this customer to preview.",
      "invoice_upcoming_none",
    );

    const invoice = await billingOverview.getUpcomingInvoice(
      "cus_Ux92Y3zIudpXf6",
      freeSubscription(),
    );

    assert.equal(invoice, null);
  });

  it("falls back to a placeholder line id and description", async () => {
    state.previewResult = {
      amount_due: 500,
      subtotal: 500,
      total: 500,
      currency: null,
      period_end: null,
      lines: { data: [{ amount: 500 }] },
    };

    const invoice = await billingOverview.getUpcomingInvoice(
      "cus_Ux92Y3zIudpXf6",
      activeSubscription(),
    );

    assert.equal(invoice.lines[0].id, "line-0");
    assert.equal(invoice.lines[0].description, "Usage");
    assert.equal(invoice.currency, "USD");
    assert.equal(invoice.periodEnd, null);
  });
});

describe("getBillingOverview", () => {
  beforeEach(() => {
    state.pendingInvoiceItems = [];
    state.previewCalls = [];
    state.invoiceItemListCalls = [];
    state.previewResult = previewInvoice();
    state.previewError = null;
  });

  it("returns the free shape without touching Stripe for a null customer", async () => {
    const overview = await billingOverview.getBillingOverview({
      stripeCustomerId: null,
    });

    assert.equal(overview.creditBalanceUsd, 0);
    assert.equal(overview.upcomingInvoice, null);
    assert.equal(state.previewCalls.length, 0);
  });

  it("reuses the resolved subscription to scope the preview", async () => {
    const overview = await billingOverview.getBillingOverview({
      stripeCustomerId: "cus_Ux92Y3zIudpXf6",
    });

    assert.equal(overview.creditBalanceUsd, 12.5);
    assert.equal(overview.upcomingInvoice.amountDueUsd, 25);
    assert.deepEqual(state.previewCalls, [
      { customer: "cus_Ux92Y3zIudpXf6", subscription: "sub_active" },
    ]);
  });
});
