import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const calls = [];

const ledgerUsage = loadTsModule("accountDashboard/lib/ledger-usage.ts", {
  "@/lib/ledger": {
    usdToMicros: (usd) => BigInt(Math.round(usd * 1_000_000)),
    debitUsage: async (params) => {
      calls.push(params);
      return {
        creditDebitMicros: 1n,
        balanceAfterMicros: 2n,
        applied: true,
      };
    },
  },
});

describe("debitLedgerUsage correlation metadata", () => {
  beforeEach(() => {
    calls.length = 0;
  });

  it("records chatId and messageId so displayed cost can be attributed", async () => {
    await ledgerUsage.debitLedgerUsage({
      stripeCustomerId: "cus_a",
      rawUsd: 0.0647,
      creditMarkup: 1.35,
      idempotencyKey: "usage_call_1",
      chatId: "chat-1",
      messageId: "msg-1",
    });

    assert.equal(calls.length, 1);
    assert.deepEqual(calls[0].metadata, {
      rawUsd: 0.0647,
      chatId: "chat-1",
      messageId: "msg-1",
    });
  });

  it("omits correlation keys when they are absent", async () => {
    await ledgerUsage.debitLedgerUsage({
      stripeCustomerId: "cus_a",
      rawUsd: 0.01,
      creditMarkup: 1.35,
      idempotencyKey: "usage_call_2",
    });

    assert.deepEqual(calls[0].metadata, { rawUsd: 0.01 });
  });

  it("keeps every step of one turn on the same message id", async () => {
    for (const [index, rawUsd] of [0.02, 0.03, 0.04].entries()) {
      await ledgerUsage.debitLedgerUsage({
        stripeCustomerId: "cus_a",
        rawUsd,
        creditMarkup: 1.35,
        idempotencyKey: `usage_step_${index}`,
        chatId: "chat-1",
        messageId: "msg-1",
      });
    }

    assert.equal(calls.length, 3);
    for (const call of calls) {
      assert.equal(call.metadata.messageId, "msg-1");
      assert.equal(call.metadata.chatId, "chat-1");
    }
    assert.deepEqual(
      calls.map((call) => call.idempotencyKey),
      ["usage_step_0", "usage_step_1", "usage_step_2"],
    );
  });

  it("does not debit a non-positive amount", async () => {
    const result = await ledgerUsage.debitLedgerUsage({
      stripeCustomerId: "cus_a",
      rawUsd: 0,
      creditMarkup: 1.35,
      idempotencyKey: "usage_zero",
      chatId: "chat-1",
      messageId: "msg-1",
    });

    assert.equal(calls.length, 0);
    assert.equal(result.applied, false);
  });
});
