import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

let ledgerBalance = 42;

const credits = loadTsModule("accountDashboard/lib/credits.ts", {
  "@/lib/ledger": {
    getLedgerBalanceUsd: async () => ledgerBalance,
    grantCredits: async () => ({ inserted: true }),
    usdToMicros: (n) => BigInt(Math.round(n * 1_000_000)),
  },
  "@/lib/plans": {},
});

const VALID_CUSTOMER = "cus_ABCDEFGHIJKLMN";

describe("getCreditBalance", () => {
  it("returns the ledger balance for a valid customer", async () => {
    ledgerBalance = 42;
    assert.equal(await credits.getCreditBalance(VALID_CUSTOMER), 42);
  });

  it("rejects a malformed Stripe customer id", async () => {
    await assert.rejects(
      () => credits.getCreditBalance("not-a-customer"),
      /Invalid Stripe customer ID format/,
    );
  });
});
