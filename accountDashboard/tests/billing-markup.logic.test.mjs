import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const markup = loadTsModule("accountDashboard/lib/pricing-markup.ts");

describe("computeBilledUsd", () => {
  it("applies the credit markup while credits remain", () => {
    const billed = markup.computeBilledUsd({
      rawUsd: 0.1,
      balanceUsd: 100,
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: false,
    });
    assert.ok(Math.abs(billed - 0.125) < 1e-9);
  });

  it("applies the overage markup once credits are exhausted", () => {
    const billed = markup.computeBilledUsd({
      rawUsd: 0.1,
      balanceUsd: 0,
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: true,
    });
    assert.ok(Math.abs(billed - 0.15) < 1e-9);
  });

  it("splits a completion straddling the credit boundary", () => {
    const billed = markup.computeBilledUsd({
      rawUsd: 0.2,
      balanceUsd: 0.125,
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: true,
    });
    assert.ok(Math.abs(billed - 0.275) < 1e-9);
  });

  it("never bills past the balance when overages are disabled", () => {
    const billed = markup.computeBilledUsd({
      rawUsd: 0.2,
      balanceUsd: 0.125,
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: false,
    });
    assert.ok(Math.abs(billed - 0.125) < 1e-9);
  });

  it("bills nothing beyond an exhausted balance when overages are disabled", () => {
    const billed = markup.computeBilledUsd({
      rawUsd: 0.1,
      balanceUsd: 0,
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: false,
    });
    assert.equal(billed, 0);
  });

  it("returns zero for non-positive raw cost", () => {
    assert.equal(
      markup.computeBilledUsd({
        rawUsd: 0,
        balanceUsd: 10,
        creditMarkup: 1.25,
        overageMarkup: 1.5,
        overagesEnabled: true,
      }),
      0,
    );
  });
});
