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

const M = 1_000_000n;
const usd = (n) => BigInt(Math.round(n * 1_000_000));

describe("computeBilledMicros (integer ledger split)", () => {
  it("applies the credit markup while credits remain", () => {
    const r = markup.computeBilledMicros({
      rawMicros: usd(0.1),
      balanceMicros: usd(100),
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: false,
    });
    assert.equal(r.billedMicros, usd(0.125));
    assert.equal(r.creditPortionMicros, usd(0.125));
    assert.equal(r.overagePortionMicros, 0n);
  });

  it("applies the overage markup once credits are exhausted", () => {
    const r = markup.computeBilledMicros({
      rawMicros: usd(0.1),
      balanceMicros: 0n,
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: true,
    });
    assert.equal(r.billedMicros, usd(0.15));
    assert.equal(r.creditPortionMicros, 0n);
    assert.equal(r.overagePortionMicros, usd(0.15));
  });

  it("splits a completion straddling the credit boundary", () => {
    const r = markup.computeBilledMicros({
      rawMicros: usd(0.2),
      balanceMicros: usd(0.125),
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: true,
    });
    // $0.125 credit covers $0.10 raw; remaining $0.10 raw bills at 1.5x = $0.15.
    assert.equal(r.billedMicros, usd(0.275));
    assert.equal(r.creditPortionMicros, usd(0.125));
    assert.equal(r.overagePortionMicros, usd(0.15));
  });

  it("never bills past the balance when overages are disabled", () => {
    const r = markup.computeBilledMicros({
      rawMicros: usd(0.2),
      balanceMicros: usd(0.125),
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: false,
    });
    assert.equal(r.billedMicros, usd(0.125));
    assert.equal(r.overagePortionMicros, 0n);
  });

  it("returns zero for non-positive raw cost", () => {
    const r = markup.computeBilledMicros({
      rawMicros: 0n,
      balanceMicros: usd(10),
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      overagesEnabled: true,
    });
    assert.equal(r.billedMicros, 0n);
  });

  it("stays in integers with no float drift over many small debits", () => {
    // 1000 tiny raw costs of $0.000001 each at 1.25x should bill exactly.
    let total = 0n;
    for (let i = 0; i < 1000; i++) {
      total += markup.computeBilledMicros({
        rawMicros: usd(0.000001),
        balanceMicros: usd(100),
        creditMarkup: 1.25,
        overageMarkup: 1.5,
        overagesEnabled: false,
      }).billedMicros;
    }
    // 1000 * round(1 * 1.25) micros = 1000 micros exactly.
    assert.equal(total, 1000n);
    void M;
  });
});
