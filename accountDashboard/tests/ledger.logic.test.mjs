import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const COL = Symbol("col");
function col(name) {
  return { [COL]: name };
}
function isCol(v) {
  return v && typeof v === "object" && COL in v;
}

function makeSql() {
  const tag = (strings, ...values) => {
    let text = "";
    for (let i = 0; i < strings.length; i++) {
      text += strings[i];
      if (i < values.length) {
        text += isCol(values[i]) ? `{${values[i][COL]}}` : `{v${i}}`;
      }
    }
    text = text.replace(/\s+/g, " ").trim();
    const boundValues = values.map((v, i) => ({ v, i, isCol: isCol(v) }));
    return {
      __sql: true,
      predicate: buildPredicate(text, boundValues),
      isSum: /COALESCE\(SUM\(/i.test(text),
    };
  };
  return tag;
}

function boundOnly(boundValues) {
  return boundValues.filter((b) => !b.isCol).map((b) => b.v);
}

function buildPredicate(text, boundValues) {
  const vals = boundOnly(boundValues);
  return (row) => {
    const customer = vals.find(
      (v) => typeof v === "string" && v.startsWith("cus_"),
    );
    if (customer && row.stripeCustomerId !== customer) return false;

    const bothOverageTypes = /'overage_debit',\s*'overage_settlement'/.test(
      text,
    );
    if (bothOverageTypes && /NOT IN/i.test(text)) {
      if (
        row.entryType === "overage_debit" ||
        row.entryType === "overage_settlement"
      ) {
        return false;
      }
    } else if (bothOverageTypes) {
      if (
        row.entryType !== "overage_debit" &&
        row.entryType !== "overage_settlement"
      ) {
        return false;
      }
    } else if (/'overage_debit'/.test(text) && /<>|!=/.test(text)) {
      if (row.entryType === "overage_debit") return false;
    } else if (/'overage_debit'/.test(text)) {
      if (row.entryType !== "overage_debit") return false;
    }
    if (/\{idempotency_key\}.*IN/i.test(text)) {
      const keys = vals.filter(
        (v) => typeof v === "string" && !v.startsWith("cus_"),
      );
      return keys.includes(row.idempotencyKey);
    }
    if (/\{idempotency_key\}\s*=/i.test(text)) {
      const key = vals.find(
        (v) => typeof v === "string" && !v.startsWith("cus_"),
      );
      if (key !== undefined) return row.idempotencyKey === key;
    }
    if (/\{cycle_id\}\s*=/i.test(text)) {
      const cyc = vals.find(
        (v) => typeof v === "string" && !v.startsWith("cus_"),
      );
      if (cyc !== undefined && row.cycleId !== cyc) return false;
    }
    return true;
  };
}

function fakeDb() {
  const rows = [];
  let nextId = 1n;

  function insertValues(values, ignoreConflict) {
    const key = values.idempotencyKey;
    if (rows.some((r) => r.idempotencyKey === key)) {
      if (ignoreConflict) return [];
      throw new Error(`duplicate key: ${key}`);
    }
    const row = {
      id: nextId++,
      stripeCustomerId: values.stripeCustomerId,
      entryType: values.entryType,
      amountMicros: BigInt(values.amountMicros),
      cycleId: values.cycleId ?? null,
      idempotencyKey: key,
      metadata: values.metadata ?? {},
    };
    rows.push(row);
    return [{ id: row.id }];
  }

  function makeSelect(fields) {
    let cond = { predicate: () => true, isSum: false };
    const builder = {
      from() {
        return builder;
      },
      where(c) {
        cond = c;
        return builder;
      },
      for() {
        return builder;
      },
      then(resolve, reject) {
        try {
          const matched = rows.filter(cond.predicate);
          if (fields && fields.total !== undefined) {
            const sum = matched.reduce((s, r) => s + r.amountMicros, 0n);
            resolve([{ total: sum.toString() }]);
            return;
          }
          resolve(
            matched.map((r) => ({
              id: r.id,
              entryType: r.entryType,
              amountMicros: r.amountMicros,
              cycleId: r.cycleId,
              idempotencyKey: r.idempotencyKey,
              metadata: r.metadata,
            })),
          );
        } catch (err) {
          reject(err);
        }
      },
    };
    return builder;
  }

  const api = {
    rows,
    select(fields) {
      return makeSelect(fields);
    },
    update() {
      let mergeMetered = false;
      const chain = {
        set(values) {
          // The metered flag update passes a sql`...|| '{"metered": true}'`
          // expression for metadata; detect it structurally.
          if (values && values.metadata) mergeMetered = true;
          return chain;
        },
        where(c) {
          chain._cond = c;
          return chain;
        },
        returning() {
          const matched = rows.filter(chain._cond.predicate);
          for (const r of matched) {
            if (mergeMetered) {
              r.metadata = { ...(r.metadata ?? {}), metered: true };
            }
          }
          return Promise.resolve(matched.map((r) => ({ id: r.id })));
        },
      };
      return chain;
    },
    insert() {
      return {
        values(values) {
          let ignoreConflict = false;
          const chain = {
            onConflictDoNothing() {
              ignoreConflict = true;
              return chain;
            },
            returning() {
              return Promise.resolve(insertValues(values, ignoreConflict));
            },
            then(resolve, reject) {
              try {
                insertValues(values, ignoreConflict);
                resolve(undefined);
              } catch (err) {
                reject(err);
              }
            },
          };
          return chain;
        },
      };
    },
    async transaction(fn) {
      return fn(api);
    },
  };
  return api;
}

const state = { db: null };

const ledger = loadTsModule("accountDashboard/lib/ledger.ts", {
  "@/lib/db": { getDb: async () => state.db },
  "@/lib/schema": {
    creditLedger: {
      stripeCustomerId: col("stripe_customer_id"),
      entryType: col("entry_type"),
      amountMicros: col("amount_micros"),
      idempotencyKey: col("idempotency_key"),
      cycleId: col("cycle_id"),
      id: col("id"),
    },
  },
  "drizzle-orm": { sql: makeSql() },
});

describe("ledger core", () => {
  beforeEach(() => {
    state.db = fakeDb();
  });

  it("balance is the signed sum of entries", async () => {
    await ledger.grantCredits({
      stripeCustomerId: "cus_a",
      amountMicros: ledger.usdToMicros(20),
      idempotencyKey: "grant_1",
    });
    assert.equal(await ledger.getLedgerBalanceUsd("cus_a"), 20);

    await ledger.debitUsage({
      stripeCustomerId: "cus_a",
      rawMicros: ledger.usdToMicros(5),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "call_1",
      overagesEnabled: false,
    });
    assert.equal(await ledger.getLedgerBalanceUsd("cus_a"), 15);
  });

  it("grant is idempotent per idempotency key", async () => {
    const p = {
      stripeCustomerId: "cus_b",
      amountMicros: ledger.usdToMicros(20),
      idempotencyKey: "grant_dup",
    };
    const first = await ledger.grantCredits(p);
    const second = await ledger.grantCredits(p);
    assert.equal(first.inserted, true);
    assert.equal(second.inserted, false);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_b"), 20);
  });

  it("debit is idempotent: replay returns the same split, no double spend", async () => {
    await ledger.grantCredits({
      stripeCustomerId: "cus_c",
      amountMicros: ledger.usdToMicros(10),
      idempotencyKey: "g",
    });
    const first = await ledger.debitUsage({
      stripeCustomerId: "cus_c",
      rawMicros: ledger.usdToMicros(4),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "same_call",
      overagesEnabled: false,
    });
    const replay = await ledger.debitUsage({
      stripeCustomerId: "cus_c",
      rawMicros: ledger.usdToMicros(4),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "same_call",
      overagesEnabled: false,
    });
    assert.equal(first.applied, true);
    assert.equal(replay.applied, false);
    assert.equal(ledger.microsToUsd(replay.creditDebitMicros), 4);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_c"), 6);
  });

  it("hard-caps the debit to balance when overages are disabled", async () => {
    await ledger.grantCredits({
      stripeCustomerId: "cus_d",
      amountMicros: ledger.usdToMicros(3),
      idempotencyKey: "g",
    });
    const res = await ledger.debitUsage({
      stripeCustomerId: "cus_d",
      rawMicros: ledger.usdToMicros(10),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "c",
      overagesEnabled: false,
    });
    assert.equal(ledger.microsToUsd(res.creditDebitMicros), 3);
    assert.equal(ledger.microsToUsd(res.overageMicros), 0);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_d"), 0);
  });

  it("records the beyond-balance portion as overage when overages are enabled", async () => {
    await ledger.grantCredits({
      stripeCustomerId: "cus_e",
      amountMicros: ledger.usdToMicros(3),
      idempotencyKey: "g",
    });
    const res = await ledger.debitUsage({
      stripeCustomerId: "cus_e",
      rawMicros: ledger.usdToMicros(10),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "c",
      overagesEnabled: true,
    });
    assert.equal(ledger.microsToUsd(res.creditDebitMicros), 3);
    assert.equal(ledger.microsToUsd(res.overageMicros), 7);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_e"), 0);
    assert.equal(
      ledger.microsToUsd(await ledger.getOverageTotalMicros("cus_e")),
      7,
    );
  });

  it("expires the remaining balance at cycle end (rollover off)", async () => {
    await ledger.grantCredits({
      stripeCustomerId: "cus_f",
      amountMicros: ledger.usdToMicros(12),
      idempotencyKey: "g",
    });
    const res = await ledger.expireBalance({
      stripeCustomerId: "cus_f",
      idempotencyKey: "expire_cycle_1",
    });
    assert.equal(ledger.microsToUsd(res.expiredMicros), 12);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_f"), 0);

    const replay = await ledger.expireBalance({
      stripeCustomerId: "cus_f",
      idempotencyKey: "expire_cycle_1",
    });
    assert.equal(replay.applied, false);
  });

  it("prevents two concurrent debits from overspending the balance", async () => {
    await ledger.grantCredits({
      stripeCustomerId: "cus_g",
      amountMicros: ledger.usdToMicros(10),
      idempotencyKey: "g",
    });
    const first = await ledger.debitUsage({
      stripeCustomerId: "cus_g",
      rawMicros: ledger.usdToMicros(8),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "c1",
      overagesEnabled: false,
    });
    const second = await ledger.debitUsage({
      stripeCustomerId: "cus_g",
      rawMicros: ledger.usdToMicros(8),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "c2",
      overagesEnabled: false,
    });
    assert.equal(ledger.microsToUsd(first.creditDebitMicros), 8);
    assert.equal(ledger.microsToUsd(second.creditDebitMicros), 2);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_g"), 0);
  });

  it("applies the credit markup to raw usage while credits remain", async () => {
    await ledger.grantCredits({
      stripeCustomerId: "cus_h",
      amountMicros: ledger.usdToMicros(20),
      idempotencyKey: "g",
    });
    const res = await ledger.debitUsage({
      stripeCustomerId: "cus_h",
      rawMicros: ledger.usdToMicros(4),
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      idempotencyKey: "c",
      overagesEnabled: true,
    });
    assert.equal(ledger.microsToUsd(res.creditDebitMicros), 5);
    assert.equal(ledger.microsToUsd(res.overageMicros), 0);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_h"), 15);
  });
});

describe("ledger debit prices under the lock (concurrency repricing)", () => {
  beforeEach(() => {
    state.db = fakeDb();
  });

  it("a later debit reprices its spillover at the overage markup, not credit", async () => {
    await ledger.grantCredits({
      stripeCustomerId: "cus_race",
      amountMicros: ledger.usdToMicros(10),
      idempotencyKey: "g",
    });

    const a = await ledger.debitUsage({
      stripeCustomerId: "cus_race",
      rawMicros: ledger.usdToMicros(8),
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      idempotencyKey: "A",
      overagesEnabled: true,
    });
    assert.equal(ledger.microsToUsd(a.creditDebitMicros), 10);
    assert.equal(ledger.microsToUsd(a.overageMicros), 0);

    const b = await ledger.debitUsage({
      stripeCustomerId: "cus_race",
      rawMicros: ledger.usdToMicros(6),
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      idempotencyKey: "B",
      overagesEnabled: true,
    });
    assert.equal(ledger.microsToUsd(b.creditDebitMicros), 0);
    assert.equal(ledger.microsToUsd(b.overageMicros), 9);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_race"), 0);
  });

  it("a later debit reprices a partial spillover across the credit boundary", async () => {
    await ledger.grantCredits({
      stripeCustomerId: "cus_race2",
      amountMicros: ledger.usdToMicros(10),
      idempotencyKey: "g",
    });

    await ledger.debitUsage({
      stripeCustomerId: "cus_race2",
      rawMicros: ledger.usdToMicros(7.2),
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      idempotencyKey: "A",
      overagesEnabled: true,
    });
    assert.equal(await ledger.getLedgerBalanceUsd("cus_race2"), 1);

    const b = await ledger.debitUsage({
      stripeCustomerId: "cus_race2",
      rawMicros: ledger.usdToMicros(4),
      creditMarkup: 1.25,
      overageMarkup: 1.5,
      idempotencyKey: "B",
      overagesEnabled: true,
    });
    assert.equal(ledger.microsToUsd(b.creditDebitMicros), 1);
    assert.equal(ledger.microsToUsd(b.overageMicros), 4.8);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_race2"), 0);
  });
});

describe("ledger renews a cycle atomically (expire + grant in one txn)", () => {
  beforeEach(() => {
    state.db = fakeDb();
  });

  it("expires the old balance and grants the new allotment together", async () => {
    await ledger.grantCredits({
      stripeCustomerId: "cus_renew",
      amountMicros: ledger.usdToMicros(4),
      idempotencyKey: "g_prev",
    });
    const res = await ledger.renewCycle({
      stripeCustomerId: "cus_renew",
      grantMicros: ledger.usdToMicros(20),
      expireIdempotencyKey: "expire_inv_1",
      grantIdempotencyKey: "grant_plan_credits_inv_1",
      cycleId: "sub_1:2026",
    });
    assert.equal(ledger.microsToUsd(res.expiredMicros), 4);
    assert.equal(ledger.microsToUsd(res.grantedMicros), 20);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_renew"), 20);
  });

  it("grants without expiring when there is nothing left", async () => {
    const res = await ledger.renewCycle({
      stripeCustomerId: "cus_renew_empty",
      grantMicros: ledger.usdToMicros(20),
      expireIdempotencyKey: "expire_inv_2",
      grantIdempotencyKey: "grant_plan_credits_inv_2",
      cycleId: "sub_2:2026",
    });
    assert.equal(ledger.microsToUsd(res.expiredMicros), 0);
    assert.equal(ledger.microsToUsd(res.grantedMicros), 20);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_renew_empty"), 20);
  });

  it("is idempotent: a webhook replay never double-expires or double-grants", async () => {
    await ledger.grantCredits({
      stripeCustomerId: "cus_renew_dup",
      amountMicros: ledger.usdToMicros(3),
      idempotencyKey: "g_prev",
    });
    const params = {
      stripeCustomerId: "cus_renew_dup",
      grantMicros: ledger.usdToMicros(20),
      expireIdempotencyKey: "expire_inv_3",
      grantIdempotencyKey: "grant_plan_credits_inv_3",
      cycleId: "sub_3:2026",
    };
    const first = await ledger.renewCycle(params);
    assert.equal(ledger.microsToUsd(first.expiredMicros), 3);
    assert.equal(ledger.microsToUsd(first.grantedMicros), 20);

    const replay = await ledger.renewCycle(params);
    assert.equal(ledger.microsToUsd(replay.expiredMicros), 0);
    assert.equal(ledger.microsToUsd(replay.grantedMicros), 0);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_renew_dup"), 20);
    assert.equal(
      state.db.rows.filter((r) => r.idempotencyKey === "expire_inv_3").length,
      1,
    );
    assert.equal(
      state.db.rows.filter(
        (r) => r.idempotencyKey === "grant_plan_credits_inv_3",
      ).length,
      1,
    );
  });

  it("replay of a no-leftover renewal does not expire the fresh grant", async () => {
    const params = {
      stripeCustomerId: "cus_renew_noexp",
      grantMicros: ledger.usdToMicros(20),
      expireIdempotencyKey: "expire_inv_ne",
      grantIdempotencyKey: "grant_plan_credits_inv_ne",
      cycleId: "sub_ne:2026",
    };
    const first = await ledger.renewCycle(params);
    assert.equal(ledger.microsToUsd(first.expiredMicros), 0);
    assert.equal(ledger.microsToUsd(first.grantedMicros), 20);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_renew_noexp"), 20);

    const replay = await ledger.renewCycle(params);
    assert.equal(ledger.microsToUsd(replay.expiredMicros), 0);
    assert.equal(ledger.microsToUsd(replay.grantedMicros), 0);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_renew_noexp"), 20);
    assert.equal(
      state.db.rows.filter((r) => r.entryType === "expire").length,
      0,
    );
    assert.equal(
      state.db.rows.filter((r) => r.entryType === "grant").length,
      1,
    );
  });

  it("in-cycle usage after renewal is never mispriced as overage", async () => {
    await ledger.grantCredits({
      stripeCustomerId: "cus_gap",
      amountMicros: ledger.usdToMicros(10),
      idempotencyKey: "g_prev",
    });
    await ledger.renewCycle({
      stripeCustomerId: "cus_gap",
      grantMicros: ledger.usdToMicros(20),
      expireIdempotencyKey: "expire_inv_gap",
      grantIdempotencyKey: "grant_plan_credits_inv_gap",
      cycleId: "sub_gap:2026",
    });
    const debit = await ledger.debitUsage({
      stripeCustomerId: "cus_gap",
      rawMicros: ledger.usdToMicros(5),
      creditMarkup: 1,
      overageMarkup: 1.5,
      idempotencyKey: "post_renew",
      overagesEnabled: true,
    });
    assert.equal(ledger.microsToUsd(debit.creditDebitMicros), 5);
    assert.equal(ledger.microsToUsd(debit.overageMicros), 0);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_gap"), 15);
    assert.equal(
      ledger.microsToUsd(await ledger.getOverageTotalMicros("cus_gap")),
      0,
    );
  });
});

describe("ledger debit is idempotent under concurrent same-key retries", () => {
  beforeEach(() => {
    state.db = fakeDb();
  });

  function gatedInsertDb() {
    const base = fakeDb();
    let armed = false;
    let insertGate = null;
    let reachedInsert = null;
    const origInsert = base.insert.bind(base);
    base.insert = (...args) => {
      const chain = origInsert(...args);
      const origValues = chain.values.bind(chain);
      chain.values = (values) => {
        const inner = origValues(values);
        if (armed && values.idempotencyKey === "debit_dup") {
          armed = false;
          const origReturning = inner.returning.bind(inner);
          inner.returning = async () => {
            if (reachedInsert) reachedInsert();
            await insertGate;
            return origReturning();
          };
        }
        return inner;
      };
      return chain;
    };
    base.__armInsertPause = () => {
      let release;
      const gate = new Promise((r) => (release = r));
      let reached;
      const at = new Promise((r) => (reached = r));
      armed = true;
      insertGate = gate;
      reachedInsert = reached;
      return { release, at };
    };
    return base;
  }

  it("concurrent same-key debits: insert conflict fallback replays, no throw, no double spend", async () => {
    const db = gatedInsertDb();
    state.db = db;
    await ledger.grantCredits({
      stripeCustomerId: "cus_retry",
      amountMicros: ledger.usdToMicros(10),
      idempotencyKey: "g",
    });

    const call = () =>
      ledger.debitUsage({
        stripeCustomerId: "cus_retry",
        rawMicros: ledger.usdToMicros(4),
        creditMarkup: 1.25,
        overageMarkup: 1.5,
        idempotencyKey: "dup",
        overagesEnabled: true,
      });

    const gate = db.__armInsertPause();
    const aPromise = call();
    await gate.at;

    const b = await call();
    assert.equal(b.applied, true);
    assert.equal(ledger.microsToUsd(b.creditDebitMicros), 5);

    gate.release();
    const a = await aPromise;
    assert.equal(a.applied, false);
    assert.equal(ledger.microsToUsd(a.creditDebitMicros), 5);
    assert.equal(ledger.microsToUsd(a.overageMicros), 0);

    assert.equal(await ledger.getLedgerBalanceUsd("cus_retry"), 5);
  });

  it("does not throw and does not double-charge on a same-key retry", async () => {
    state.db = fakeDb();
    await ledger.grantCredits({
      stripeCustomerId: "cus_retry2",
      amountMicros: ledger.usdToMicros(6),
      idempotencyKey: "g",
    });
    const first = await ledger.debitUsage({
      stripeCustomerId: "cus_retry2",
      rawMicros: ledger.usdToMicros(2),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "same",
      overagesEnabled: false,
    });
    const dup = await ledger.debitUsage({
      stripeCustomerId: "cus_retry2",
      rawMicros: ledger.usdToMicros(2),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "same",
      overagesEnabled: false,
    });
    assert.equal(first.applied, true);
    assert.equal(dup.applied, false);
    assert.equal(ledger.microsToUsd(dup.creditDebitMicros), 2);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_retry2"), 4);
  });

  it("insert conflict fallback replays the committed split (belt-and-suspenders)", async () => {
    const base = fakeDb();
    let injected = false;
    const origInsert = base.insert.bind(base);
    base.insert = (...args) => {
      const chain = origInsert(...args);
      const origValues = chain.values.bind(chain);
      chain.values = (values) => {
        if (!injected && values.idempotencyKey === "debit_race") {
          injected = true;
          base.rows.push({
            id: 999n,
            stripeCustomerId: values.stripeCustomerId,
            entryType: "debit",
            amountMicros: ledger.usdToMicros(2) * -1n,
            cycleId: null,
            idempotencyKey: "debit_race",
            metadata: {},
          });
        }
        return origValues(values);
      };
      return chain;
    };
    state.db = base;

    await ledger.grantCredits({
      stripeCustomerId: "cus_conflict",
      amountMicros: ledger.usdToMicros(10),
      idempotencyKey: "g",
    });

    const res = await ledger.debitUsage({
      stripeCustomerId: "cus_conflict",
      rawMicros: ledger.usdToMicros(3),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "race",
      overagesEnabled: false,
    });
    assert.equal(res.applied, false);
    assert.equal(ledger.microsToUsd(res.creditDebitMicros), 2);
    assert.equal(ledger.microsToUsd(res.overageMicros), 0);
    assert.equal(await ledger.getLedgerBalanceUsd("cus_conflict"), 8);
  });
});

describe("ledger enforces the on-demand spend limit", () => {
  beforeEach(() => {
    state.db = fakeDb();
  });

  it("caps overage at the remaining spend-limit headroom for the cycle", async () => {
    const res = await ledger.debitUsage({
      stripeCustomerId: "cus_lim",
      rawMicros: ledger.usdToMicros(6),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "c1",
      overagesEnabled: true,
      overageLimitMicros: ledger.usdToMicros(4),
      cycleId: "sub_lim:2026",
    });
    assert.equal(ledger.microsToUsd(res.overageMicros), 4);
    assert.equal(ledger.microsToUsd(res.overageBlockedMicros), 2);
    assert.equal(
      ledger.microsToUsd(
        await ledger.getOverageTotalMicros("cus_lim", "sub_lim:2026"),
      ),
      4,
    );
  });

  it("counts prior cycle overage against the headroom", async () => {
    await ledger.debitUsage({
      stripeCustomerId: "cus_lim2",
      rawMicros: ledger.usdToMicros(3),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "c1",
      overagesEnabled: true,
      overageLimitMicros: ledger.usdToMicros(4),
      cycleId: "sub_lim2:2026",
    });
    const res = await ledger.debitUsage({
      stripeCustomerId: "cus_lim2",
      rawMicros: ledger.usdToMicros(3),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "c2",
      overagesEnabled: true,
      overageLimitMicros: ledger.usdToMicros(4),
      cycleId: "sub_lim2:2026",
    });
    assert.equal(ledger.microsToUsd(res.overageMicros), 1);
    assert.equal(ledger.microsToUsd(res.overageBlockedMicros), 2);
  });

  it("blocks all overage once the limit is already reached", async () => {
    await ledger.debitUsage({
      stripeCustomerId: "cus_lim3",
      rawMicros: ledger.usdToMicros(4),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "c1",
      overagesEnabled: true,
      overageLimitMicros: ledger.usdToMicros(4),
      cycleId: "sub_lim3:2026",
    });
    const res = await ledger.debitUsage({
      stripeCustomerId: "cus_lim3",
      rawMicros: ledger.usdToMicros(2),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "c2",
      overagesEnabled: true,
      overageLimitMicros: ledger.usdToMicros(4),
      cycleId: "sub_lim3:2026",
    });
    assert.equal(ledger.microsToUsd(res.overageMicros), 0);
    assert.equal(ledger.microsToUsd(res.overageBlockedMicros), 2);
  });

  it("does not cap overage when no spend limit is set", async () => {
    const res = await ledger.debitUsage({
      stripeCustomerId: "cus_lim4",
      rawMicros: ledger.usdToMicros(9),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "c1",
      overagesEnabled: true,
      overageLimitMicros: null,
      cycleId: "sub_lim4:2026",
    });
    assert.equal(ledger.microsToUsd(res.overageMicros), 9);
    assert.equal(ledger.microsToUsd(res.overageBlockedMicros), 0);
  });
});

describe("ledger tracks overage meter state for idempotent retries", () => {
  beforeEach(() => {
    state.db = fakeDb();
  });

  it("a fresh debit reports overageAlreadyMetered=false", async () => {
    const res = await ledger.debitUsage({
      stripeCustomerId: "cus_m1",
      rawMicros: ledger.usdToMicros(5),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "m1",
      overagesEnabled: true,
      overageLimitMicros: null,
      cycleId: "sub_m1:2026",
    });
    assert.equal(res.applied, true);
    assert.equal(res.overageAlreadyMetered, false);
    assert.equal(ledger.microsToUsd(res.overageMicros), 5);
  });

  it("replay after metering reports overageAlreadyMetered=true", async () => {
    await ledger.debitUsage({
      stripeCustomerId: "cus_m2",
      rawMicros: ledger.usdToMicros(5),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "m2",
      overagesEnabled: true,
      overageLimitMicros: null,
      cycleId: "sub_m2:2026",
    });
    const marked = await ledger.markOverageMetered({
      stripeCustomerId: "cus_m2",
      idempotencyKey: "m2",
    });
    assert.equal(marked.updated, true);

    const replay = await ledger.debitUsage({
      stripeCustomerId: "cus_m2",
      rawMicros: ledger.usdToMicros(5),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "m2",
      overagesEnabled: true,
      overageLimitMicros: null,
      cycleId: "sub_m2:2026",
    });
    assert.equal(replay.applied, false);
    assert.equal(replay.overageAlreadyMetered, true);
    assert.equal(ledger.microsToUsd(replay.overageMicros), 5);
  });

  it("replay of a recorded-but-unmetered overage stays overageAlreadyMetered=false", async () => {
    // Simulates a debit that committed but whose meter call failed (never
    // flagged). The retry must remain un-metered so the route re-meters it.
    await ledger.debitUsage({
      stripeCustomerId: "cus_m3",
      rawMicros: ledger.usdToMicros(5),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "m3",
      overagesEnabled: true,
      overageLimitMicros: null,
      cycleId: "sub_m3:2026",
    });
    const replay = await ledger.debitUsage({
      stripeCustomerId: "cus_m3",
      rawMicros: ledger.usdToMicros(5),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "m3",
      overagesEnabled: true,
      overageLimitMicros: null,
      cycleId: "sub_m3:2026",
    });
    assert.equal(replay.applied, false);
    assert.equal(replay.overageAlreadyMetered, false);
  });

  it("markOverageMetered is a no-op when no overage entry exists", async () => {
    const res = await ledger.markOverageMetered({
      stripeCustomerId: "cus_none",
      idempotencyKey: "nope",
    });
    assert.equal(res.updated, false);
  });
});

describe("ledger overage settlement", () => {
  beforeEach(() => {
    state.db = fakeDb();
  });

  it("nets a settlement against gross overage for the unsettled total", async () => {
    await ledger.grantCredits({
      stripeCustomerId: "cus_s",
      amountMicros: ledger.usdToMicros(3),
      idempotencyKey: "g",
    });
    await ledger.debitUsage({
      stripeCustomerId: "cus_s",
      rawMicros: ledger.usdToMicros(10),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "c1",
      overagesEnabled: true,
      cycleId: "sub_s:2026",
    });

    assert.equal(
      ledger.microsToUsd(
        await ledger.getOverageTotalMicros("cus_s", "sub_s:2026"),
      ),
      7,
    );
    assert.equal(
      ledger.microsToUsd(
        await ledger.getUnsettledOverageMicros("cus_s", "sub_s:2026"),
      ),
      7,
    );

    await ledger.recordOverageSettlement({
      stripeCustomerId: "cus_s",
      settledMicros: ledger.usdToMicros(7),
      idempotencyKey: "settle_1",
      cycleId: "sub_s:2026",
    });

    assert.equal(
      ledger.microsToUsd(
        await ledger.getOverageTotalMicros("cus_s", "sub_s:2026"),
      ),
      7,
    );
    assert.equal(
      ledger.microsToUsd(
        await ledger.getUnsettledOverageMicros("cus_s", "sub_s:2026"),
      ),
      0,
    );
    assert.equal(await ledger.getLedgerBalanceUsd("cus_s"), 0);
  });

  it("restores overage headroom after settlement so new overage is allowed", async () => {
    const limit = ledger.usdToMicros(4);
    await ledger.debitUsage({
      stripeCustomerId: "cus_h",
      rawMicros: ledger.usdToMicros(4),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "c1",
      overagesEnabled: true,
      overageLimitMicros: limit,
      cycleId: "sub_h:2026",
    });

    const blocked = await ledger.debitUsage({
      stripeCustomerId: "cus_h",
      rawMicros: ledger.usdToMicros(2),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "c2",
      overagesEnabled: true,
      overageLimitMicros: limit,
      cycleId: "sub_h:2026",
    });
    assert.equal(ledger.microsToUsd(blocked.overageMicros), 0);
    assert.equal(ledger.microsToUsd(blocked.overageBlockedMicros), 2);

    await ledger.recordOverageSettlement({
      stripeCustomerId: "cus_h",
      settledMicros: limit,
      idempotencyKey: "settle_h",
      cycleId: "sub_h:2026",
    });

    const allowed = await ledger.debitUsage({
      stripeCustomerId: "cus_h",
      rawMicros: ledger.usdToMicros(2),
      creditMarkup: 1,
      overageMarkup: 1,
      idempotencyKey: "c3",
      overagesEnabled: true,
      overageLimitMicros: limit,
      cycleId: "sub_h:2026",
    });
    assert.equal(ledger.microsToUsd(allowed.overageMicros), 2);
    assert.equal(ledger.microsToUsd(allowed.overageBlockedMicros), 0);
  });
});
