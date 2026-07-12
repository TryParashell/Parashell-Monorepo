import { describe, it, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const markup = loadTsModule("accountDashboard/lib/pricing-markup.ts");
const internalAuth = loadTsModule("accountDashboard/lib/internal-auth.ts");
const meter = loadTsModule("accountDashboard/lib/billing-meter.ts");

describe("computeBilledUsd edge cases", () => {
  it("treats a negative balance as fully exhausted", () => {
    const billed = markup.computeBilledUsd({
      rawUsd: 0.1,
      balanceUsd: -5,
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: true,
    });
    assert.ok(Math.abs(billed - 0.15) < 1e-9);
  });

  it("bills nothing on a negative balance when overages are disabled", () => {
    const billed = markup.computeBilledUsd({
      rawUsd: 0.1,
      balanceUsd: -5,
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: false,
    });
    assert.equal(billed, 0);
  });

  it("returns zero for negative raw cost", () => {
    assert.equal(
      markup.computeBilledUsd({
        rawUsd: -1,
        balanceUsd: 10,
        creditMarkup: 1.25,
        overageMarkup: 1.5,
        overagesEnabled: true,
      }),
      0,
    );
  });

  it("returns zero for non-finite raw cost", () => {
    assert.equal(
      markup.computeBilledUsd({
        rawUsd: Number.NaN,
        balanceUsd: 10,
        creditMarkup: 1.25,
        overageMarkup: 1.5,
        overagesEnabled: true,
      }),
      0,
    );
  });

  it("passes cost through unchanged at a 1x markup with credit", () => {
    const billed = markup.computeBilledUsd({
      rawUsd: 0.1,
      balanceUsd: 100,
      creditMarkup: 1,
      overageMarkup: 1,
      overagesEnabled: false,
    });
    assert.ok(Math.abs(billed - 0.1) < 1e-9);
  });

  it("bills a large overage entirely at the overage rate when no credit", () => {
    const billed = markup.computeBilledUsd({
      rawUsd: 40,
      balanceUsd: 0,
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: true,
    });
    assert.ok(Math.abs(billed - 60) < 1e-9);
  });
});

describe("markup env parsing", () => {
  const originalCredit = process.env.STRIPE_CREDIT_MARKUP;
  const originalOverage = process.env.STRIPE_OVERAGE_MARKUP;

  afterEach(() => {
    if (originalCredit === undefined) delete process.env.STRIPE_CREDIT_MARKUP;
    else process.env.STRIPE_CREDIT_MARKUP = originalCredit;
    if (originalOverage === undefined) delete process.env.STRIPE_OVERAGE_MARKUP;
    else process.env.STRIPE_OVERAGE_MARKUP = originalOverage;
  });

  it("defaults when unset", () => {
    delete process.env.STRIPE_CREDIT_MARKUP;
    delete process.env.STRIPE_OVERAGE_MARKUP;
    assert.equal(markup.getCreditMarkup(), 1.25);
    // Overage markup falls back to the credit markup when unset, so a single
    // configured markup applies to both credit and overage usage.
    assert.equal(markup.getOverageMarkup(), 1.25);
  });

  it("reads a valid override", () => {
    process.env.STRIPE_CREDIT_MARKUP = "2";
    process.env.STRIPE_OVERAGE_MARKUP = "3.5";
    assert.equal(markup.getCreditMarkup(), 2);
    assert.equal(markup.getOverageMarkup(), 3.5);
  });

  it("falls back on non-numeric, below-one, and empty values", () => {
    process.env.STRIPE_CREDIT_MARKUP = "abc";
    assert.equal(markup.getCreditMarkup(), 1.25);
    process.env.STRIPE_CREDIT_MARKUP = "0.5";
    assert.equal(markup.getCreditMarkup(), 1.25);
    process.env.STRIPE_CREDIT_MARKUP = "   ";
    assert.equal(markup.getCreditMarkup(), 1.25);
  });
});

describe("usdToMeterUnits", () => {
  const original = process.env.STRIPE_METER_UNITS_PER_USD;

  afterEach(() => {
    if (original === undefined) delete process.env.STRIPE_METER_UNITS_PER_USD;
    else process.env.STRIPE_METER_UNITS_PER_USD = original;
  });

  it("preserves sub-cent usage at micro-dollar granularity by default", () => {
    delete process.env.STRIPE_METER_UNITS_PER_USD;
    assert.equal(meter.usdToMeterUnits(0.001), 1000);
    assert.equal(meter.usdToMeterUnits(0.0000004), 0);
    assert.equal(meter.usdToMeterUnits(0.0000006), 1);
  });

  it("returns zero for non-positive or non-finite amounts", () => {
    assert.equal(meter.usdToMeterUnits(0), 0);
    assert.equal(meter.usdToMeterUnits(-1), 0);
    assert.equal(meter.usdToMeterUnits(Number.NaN), 0);
  });

  it("honors a configured units-per-usd scale", () => {
    process.env.STRIPE_METER_UNITS_PER_USD = "100";
    assert.equal(meter.getMeterUnitsPerUsd(), 100);
    assert.equal(meter.usdToMeterUnits(0.25), 25);
  });

  it("falls back to the default for invalid scale values", () => {
    process.env.STRIPE_METER_UNITS_PER_USD = "abc";
    assert.equal(meter.getMeterUnitsPerUsd(), 1_000_000);
    process.env.STRIPE_METER_UNITS_PER_USD = "0";
    assert.equal(meter.getMeterUnitsPerUsd(), 1_000_000);
  });
});

describe("verifyInternalSecret", () => {
  const original = process.env.INTERNAL_BILLING_SECRET;

  function request(headerValue) {
    const headers = {};
    if (headerValue !== undefined) {
      headers["x-internal-billing-secret"] = headerValue;
    }
    return new Request("http://internal.test/", { headers });
  }

  beforeEach(() => {
    process.env.INTERNAL_BILLING_SECRET = "correct-horse-battery-staple";
  });

  afterEach(() => {
    if (original === undefined) delete process.env.INTERNAL_BILLING_SECRET;
    else process.env.INTERNAL_BILLING_SECRET = original;
  });

  it("accepts a matching secret", () => {
    assert.equal(
      internalAuth.verifyInternalSecret(
        request("correct-horse-battery-staple"),
      ),
      true,
    );
  });

  it("rejects a mismatched secret", () => {
    assert.equal(internalAuth.verifyInternalSecret(request("wrong")), false);
  });

  it("rejects a missing header", () => {
    assert.equal(internalAuth.verifyInternalSecret(request(undefined)), false);
  });

  it("rejects when the env secret is unset", () => {
    delete process.env.INTERNAL_BILLING_SECRET;
    assert.equal(
      internalAuth.verifyInternalSecret(
        request("correct-horse-battery-staple"),
      ),
      false,
    );
  });

  it("rejects a secret of a different length", () => {
    assert.equal(
      internalAuth.verifyInternalSecret(
        request("correct-horse-battery-staple-extra"),
      ),
      false,
    );
  });
});
