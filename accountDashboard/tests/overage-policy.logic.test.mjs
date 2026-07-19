import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const policy = loadTsModule("accountDashboard/lib/overage-policy.ts");

describe("server-side overage policy", () => {
  it("sets increasing hard caps for paid plans", () => {
    assert.equal(policy.getHardOverageCapUsd("free"), 0);
    assert.equal(policy.getHardOverageCapUsd("pro"), 50);
    assert.equal(policy.getHardOverageCapUsd("power"), 150);
    assert.equal(policy.getHardOverageCapUsd("ultra"), 500);
  });

  it("fails closed for an unknown plan", () => {
    assert.equal(policy.getHardOverageCapUsd("enterprise"), 0);
  });

  it("uses the server cap when the customer configured no limit", () => {
    assert.equal(policy.getEffectiveOverageLimitUsd("pro", null), 50);
  });

  it("keeps a lower customer-configured limit", () => {
    assert.equal(policy.getEffectiveOverageLimitUsd("power", 40), 40);
  });

  it("silently clamps a higher customer-configured limit", () => {
    assert.equal(policy.getEffectiveOverageLimitUsd("ultra", 900), 500);
  });

  it("sets invoice thresholds to 75 percent of each hard cap", () => {
    assert.equal(policy.getSoftInvoiceThresholdUsd("pro"), 37.5);
    assert.equal(policy.getSoftInvoiceThresholdUsd("power"), 112.5);
    assert.equal(policy.getSoftInvoiceThresholdUsd("ultra"), 375);
  });

  it("converts soft thresholds to Stripe meter units", () => {
    assert.equal(
      policy.getSoftInvoiceThresholdUnits("pro", 1_000_000),
      37_500_000,
    );
  });
});
