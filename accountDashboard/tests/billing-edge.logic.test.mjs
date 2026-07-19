import { describe, it, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const markup = loadTsModule("accountDashboard/lib/pricing-markup.ts");
const internalAuth = loadTsModule("accountDashboard/lib/internal-auth.ts");

describe("computeBilledUsd edge cases", () => {
  it("bills nothing on a negative balance", () => {
    const billed = markup.computeBilledUsd({
      rawUsd: 0.1,
      balanceUsd: -5,
      creditMarkup: 1.25,
    });
    assert.equal(billed, 0);
  });

  it("returns zero for negative raw cost", () => {
    assert.equal(
      markup.computeBilledUsd({
        rawUsd: -1,
        balanceUsd: 10,
        creditMarkup: 1.25,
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
      }),
      0,
    );
  });

  it("passes cost through unchanged at a 1x markup with credit", () => {
    const billed = markup.computeBilledUsd({
      rawUsd: 0.1,
      balanceUsd: 100,
      creditMarkup: 1,
    });
    assert.ok(Math.abs(billed - 0.1) < 1e-9);
  });

  it("never bills past the remaining balance", () => {
    const billed = markup.computeBilledUsd({
      rawUsd: 40,
      balanceUsd: 0.125,
      creditMarkup: 1.25,
    });
    assert.ok(Math.abs(billed - 0.125) < 1e-9);
  });
});

describe("markup env parsing", () => {
  const originalCredit = process.env.STRIPE_CREDIT_MARKUP;

  afterEach(() => {
    if (originalCredit === undefined) delete process.env.STRIPE_CREDIT_MARKUP;
    else process.env.STRIPE_CREDIT_MARKUP = originalCredit;
  });

  it("defaults when unset", () => {
    delete process.env.STRIPE_CREDIT_MARKUP;
    assert.equal(markup.getCreditMarkup(), 1.25);
  });

  it("reads a valid override", () => {
    process.env.STRIPE_CREDIT_MARKUP = "2";
    assert.equal(markup.getCreditMarkup(), 2);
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
