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
    });
    assert.ok(Math.abs(billed - 0.125) < 1e-9);
  });

  it("never bills past the balance once credits run low", () => {
    const billed = markup.computeBilledUsd({
      rawUsd: 0.2,
      balanceUsd: 0.125,
      creditMarkup: 1.25,
    });
    assert.ok(Math.abs(billed - 0.125) < 1e-9);
  });

  it("bills nothing beyond an exhausted balance", () => {
    const billed = markup.computeBilledUsd({
      rawUsd: 0.1,
      balanceUsd: 0,
      creditMarkup: 1.25,
    });
    assert.equal(billed, 0);
  });

  it("returns zero for non-positive raw cost", () => {
    assert.equal(
      markup.computeBilledUsd({
        rawUsd: 0,
        balanceUsd: 10,
        creditMarkup: 1.25,
      }),
      0,
    );
  });
});

const usd = (n) => BigInt(Math.round(n * 1_000_000));

describe("computeBilledMicros (integer ledger split)", () => {
  it("applies the credit markup while credits remain", () => {
    const r = markup.computeBilledMicros({
      rawMicros: usd(0.1),
      balanceMicros: usd(100),
      creditMarkup: 1.25,
    });
    assert.equal(r.billedMicros, usd(0.125));
    assert.equal(r.creditPortionMicros, usd(0.125));
  });

  it("caps the debit at the remaining balance", () => {
    const r = markup.computeBilledMicros({
      rawMicros: usd(0.2),
      balanceMicros: usd(0.125),
      creditMarkup: 1.25,
    });
    assert.equal(r.billedMicros, usd(0.125));
    assert.equal(r.creditPortionMicros, usd(0.125));
  });

  it("returns zero for non-positive raw cost", () => {
    const r = markup.computeBilledMicros({
      rawMicros: 0n,
      balanceMicros: usd(10),
      creditMarkup: 1.25,
    });
    assert.equal(r.billedMicros, 0n);
  });

  it("stays in integers with no float drift over many small debits", () => {
    let total = 0n;
    for (let i = 0; i < 1000; i++) {
      total += markup.computeBilledMicros({
        rawMicros: usd(0.000001),
        balanceMicros: usd(100),
        creditMarkup: 1.25,
      }).billedMicros;
    }
    assert.equal(total, 1000n);
  });
});
