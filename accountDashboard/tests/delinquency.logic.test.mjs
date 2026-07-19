import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const delinquency = loadTsModule("accountDashboard/lib/delinquency.ts");

describe("isThresholdInvoice", () => {
  it("recognizes an invoice tagged with the threshold metadata key", () => {
    assert.equal(
      delinquency.isThresholdInvoice({
        metadata: { parashell_overage_threshold: "0.75" },
      }),
      true,
    );
  });

  it("ignores an ordinary invoice", () => {
    assert.equal(
      delinquency.isThresholdInvoice({ metadata: { foo: "bar" } }),
      false,
    );
    assert.equal(delinquency.isThresholdInvoice({ metadata: null }), false);
  });
});

describe("evaluateDelinquency", () => {
  it("is not delinquent with an active subscription and no open invoices", () => {
    const state = delinquency.evaluateDelinquency({
      subscriptionStatus: "active",
      openThresholdInvoices: [],
    });
    assert.equal(state.isDelinquent, false);
    assert.equal(state.reason, "none");
  });

  it("is delinquent when a threshold invoice is open", () => {
    const state = delinquency.evaluateDelinquency({
      subscriptionStatus: "active",
      openThresholdInvoices: [{ amount_due: 3750, status: "open" }],
    });
    assert.equal(state.isDelinquent, true);
    assert.equal(state.reason, "unpaid_threshold_invoice");
    assert.equal(state.openThresholdInvoiceCount, 1);
    assert.ok(Math.abs(state.pastDueUsd - 37.5) < 1e-9);
  });

  it("is delinquent when the subscription itself is past_due", () => {
    const state = delinquency.evaluateDelinquency({
      subscriptionStatus: "past_due",
      openThresholdInvoices: [],
    });
    assert.equal(state.isDelinquent, true);
    assert.equal(state.reason, "past_due_subscription");
  });

  it("is delinquent when the subscription is unpaid", () => {
    const state = delinquency.evaluateDelinquency({
      subscriptionStatus: "unpaid",
      openThresholdInvoices: [],
    });
    assert.equal(state.isDelinquent, true);
    assert.equal(state.reason, "past_due_subscription");
  });

  it("prioritizes an open threshold invoice over subscription status", () => {
    const state = delinquency.evaluateDelinquency({
      subscriptionStatus: "past_due",
      openThresholdInvoices: [{ amount_due: 1000, status: "open" }],
    });
    assert.equal(state.reason, "unpaid_threshold_invoice");
  });
});
