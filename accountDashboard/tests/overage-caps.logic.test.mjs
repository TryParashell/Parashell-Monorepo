import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const caps = loadTsModule("accountDashboard/lib/overage-caps.ts");
const plans = loadTsModule("accountDashboard/lib/plans.ts");

describe("plan system overage caps", () => {
  it("hard caps the $20 pro plan at $50 of overage", () => {
    assert.equal(plans.getSystemOverageCapUsd("pro"), 50);
  });

  it("scales the hard cap up on higher plans", () => {
    assert.equal(plans.getSystemOverageCapUsd("power"), 150);
    assert.equal(plans.getSystemOverageCapUsd("ultra"), 600);
  });

  it("allows no overage on the free plan", () => {
    assert.equal(plans.getSystemOverageCapUsd("free"), 0);
  });
});

describe("resolveEffectiveOverageCap", () => {
  it("uses the system cap when the user set no limit", () => {
    const cap = caps.resolveEffectiveOverageCap({
      planSlug: "pro",
      userLimitMicros: null,
    });
    assert.equal(cap.effectiveCapUsd, 50);
    assert.equal(cap.effectiveCapMicros, 50_000_000n);
  });

  it("clamps a user limit that exceeds the hidden system cap", () => {
    const cap = caps.resolveEffectiveOverageCap({
      planSlug: "pro",
      userLimitMicros: 500_000_000n,
    });
    assert.equal(cap.effectiveCapUsd, 50);
  });

  it("honors a user limit lower than the system cap", () => {
    const cap = caps.resolveEffectiveOverageCap({
      planSlug: "power",
      userLimitMicros: 25_000_000n,
    });
    assert.equal(cap.effectiveCapUsd, 25);
  });

  it("is zero on the free plan regardless of user limit", () => {
    const cap = caps.resolveEffectiveOverageCap({
      planSlug: "free",
      userLimitMicros: 100_000_000n,
    });
    assert.equal(cap.effectiveCapUsd, 0);
  });
});

describe("highestThresholdCrossed", () => {
  it("returns null below the first soft cap", () => {
    assert.equal(
      caps.highestThresholdCrossed({ usedUsd: 30, capUsd: 50 }),
      null,
    );
  });

  it("returns 0.75 at three-quarters of the cap", () => {
    assert.equal(
      caps.highestThresholdCrossed({ usedUsd: 37.5, capUsd: 50 }),
      0.75,
    );
  });

  it("returns 0.9 past ninety percent", () => {
    assert.equal(
      caps.highestThresholdCrossed({ usedUsd: 46, capUsd: 50 }),
      0.9,
    );
  });

  it("returns 1 at the hard cap", () => {
    assert.equal(caps.highestThresholdCrossed({ usedUsd: 50, capUsd: 50 }), 1);
  });

  it("returns null for a non-positive cap", () => {
    assert.equal(caps.highestThresholdCrossed({ usedUsd: 10, capUsd: 0 }), null);
  });
});

describe("thresholdsToInvoice", () => {
  it("returns the crossed thresholds not yet invoiced", () => {
    assert.deepEqual(
      caps.thresholdsToInvoice({
        usedUsd: 46,
        capUsd: 50,
        alreadyInvoicedThresholds: [],
      }),
      [0.75, 0.9],
    );
  });

  it("skips thresholds already invoiced this cycle", () => {
    assert.deepEqual(
      caps.thresholdsToInvoice({
        usedUsd: 46,
        capUsd: 50,
        alreadyInvoicedThresholds: [0.75],
      }),
      [0.9],
    );
  });

  it("returns nothing when below the first threshold", () => {
    assert.deepEqual(
      caps.thresholdsToInvoice({
        usedUsd: 10,
        capUsd: 50,
        alreadyInvoicedThresholds: [],
      }),
      [],
    );
  });
});
