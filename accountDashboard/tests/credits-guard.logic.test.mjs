import { describe, it, afterEach } from "node:test";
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

describe("getCreditBalance ledger-backfill guard", () => {
  const originalNodeEnv = process.env.NODE_ENV;
  const originalFlag = process.env.BILLING_LEDGER_BACKFILLED;

  afterEach(() => {
    if (originalNodeEnv === undefined) delete process.env.NODE_ENV;
    else process.env.NODE_ENV = originalNodeEnv;
    if (originalFlag === undefined) delete process.env.BILLING_LEDGER_BACKFILLED;
    else process.env.BILLING_LEDGER_BACKFILLED = originalFlag;
  });

  it("reads the ledger outside production regardless of the flag", async () => {
    process.env.NODE_ENV = "development";
    delete process.env.BILLING_LEDGER_BACKFILLED;
    assert.equal(await credits.getCreditBalance(VALID_CUSTOMER), 42);
  });

  it("fails closed in production when the backfill flag is unset", async () => {
    process.env.NODE_ENV = "production";
    delete process.env.BILLING_LEDGER_BACKFILLED;
    await assert.rejects(
      () => credits.getCreditBalance(VALID_CUSTOMER),
      /has not been marked backfilled/,
    );
  });

  it("reads the ledger in production once the backfill flag is true", async () => {
    process.env.NODE_ENV = "production";
    process.env.BILLING_LEDGER_BACKFILLED = "true";
    assert.equal(await credits.getCreditBalance(VALID_CUSTOMER), 42);
  });
});
