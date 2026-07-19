import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const state = { db: null };

function fakeDb() {
  const rows = [];
  return {
    rows,
    insert() {
      return {
        values(v) {
          return {
            onConflictDoNothing() {
              if (!rows.some((r) => r.invoiceId === v.invoiceId)) {
                rows.push({ ...v });
              }
              return Promise.resolve();
            },
          };
        },
      };
    },
    select() {
      return {
        from() {
          return {
            where(pred) {
              return {
                limit() {
                  return Promise.resolve(rows.filter(pred.__fn));
                },
              };
            },
          };
        },
      };
    },
    update() {
      return {
        set(values) {
          return {
            where(pred) {
              for (const r of rows.filter(pred.__fn)) {
                Object.assign(r, values);
              }
              return Promise.resolve();
            },
          };
        },
      };
    },
  };
}

const settlements = loadTsModule(
  "accountDashboard/lib/overage-settlements.ts",
  {
    "@/lib/db": { getDb: async () => state.db },
    "@/lib/schema": {
      overageSettlements: {
        invoiceId: "invoiceId",
        stripeCustomerId: "stripeCustomerId",
        status: "status",
      },
    },
    "drizzle-orm": {
      eq: (col, val) => ({ __fn: (row) => row[col] === val }),
      and: (...preds) => ({ __fn: (row) => preds.every((p) => p.__fn(row)) }),
    },
  },
);

describe("overage settlements store", () => {
  beforeEach(() => {
    state.db = fakeDb();
  });

  it("opens a settlement and reports it as the customer's open one", async () => {
    await settlements.createOpenSettlement({
      invoiceId: "in_1",
      stripeCustomerId: "cus_1",
      cycleId: "sub_1:2026",
      amountMicros: 7_000_000n,
    });

    assert.equal(await settlements.hasOpenSettlement("cus_1"), true);
    const open = await settlements.getOpenSettlement("cus_1");
    assert.equal(open.invoiceId, "in_1");
    assert.equal(open.status, "open");
  });

  it("is idempotent on re-open of the same invoice", async () => {
    await settlements.createOpenSettlement({
      invoiceId: "in_1",
      stripeCustomerId: "cus_1",
      cycleId: null,
      amountMicros: 1_000_000n,
    });
    await settlements.createOpenSettlement({
      invoiceId: "in_1",
      stripeCustomerId: "cus_1",
      cycleId: null,
      amountMicros: 1_000_000n,
    });
    assert.equal(state.db.rows.length, 1);
  });

  it("stops gating once the settlement is marked paid", async () => {
    await settlements.createOpenSettlement({
      invoiceId: "in_1",
      stripeCustomerId: "cus_1",
      cycleId: null,
      amountMicros: 5_000_000n,
    });
    await settlements.markSettlementStatus("in_1", "paid");

    assert.equal(await settlements.hasOpenSettlement("cus_1"), false);
    assert.equal(await settlements.getOpenSettlement("cus_1"), null);
  });

  it("does not report another customer's open settlement", async () => {
    await settlements.createOpenSettlement({
      invoiceId: "in_1",
      stripeCustomerId: "cus_1",
      cycleId: null,
      amountMicros: 5_000_000n,
    });
    assert.equal(await settlements.hasOpenSettlement("cus_2"), false);
  });
});
