import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

function nextResponseMock() {
  return {
    NextResponse: {
      json: (body, init) => ({ body, status: init?.status ?? 200 }),
    },
  };
}

function jsonRequest(payload) {
  return {
    headers: { get: () => null },
    json: async () => payload,
  };
}

const usageState = {
  decision: null,
  debitResult: null,
  debitParams: null,
};

const usageRoute = loadTsModule(
  "accountDashboard/app/api/internal/billing/usage/route.ts",
  {
    "next/server": nextResponseMock(),
    "@/lib/internal-auth": { verifyInternalSecret: () => true },
    "@/lib/billing-authorize": {
      authorizeUsage: async () => usageState.decision,
    },
    "@/lib/ledger": {
      microsToUsd: (m) => Number(m) / 1_000_000,
    },
    "@/lib/ledger-usage": {
      debitLedgerUsage: async (params) => {
        usageState.debitParams = params;
        return usageState.debitResult;
      },
    },
  },
);

describe("internal/billing/usage route", () => {
  beforeEach(() => {
    usageState.decision = null;
    usageState.debitResult = null;
    usageState.debitParams = null;
  });

  it("returns no_account when the user has no Stripe customer", async () => {
    usageState.decision = {
      stripeCustomerId: null,
      balanceUsd: 0,
      creditMarkup: 1.25,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.2, idempotencyKey: "k3" }),
    );
    assert.equal(res.body.reason, "no_account");
    assert.equal(res.body.reported, false);
  });

  it("debits credits and reports the billed amount", async () => {
    usageState.decision = {
      stripeCustomerId: "cus_1",
      balanceUsd: 100,
      creditMarkup: 1.25,
      cycleId: "sub_1:2025",
    };
    usageState.debitResult = {
      creditDebitMicros: 125000n,
      balanceAfterMicros: 99875000n,
      applied: true,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.1, idempotencyKey: "led2" }),
    );
    assert.equal(res.status, 200);
    assert.equal(res.body.reported, true);
    assert.equal(res.body.applied, true);
    assert.ok(Math.abs(res.body.billedUsd - 0.125) < 1e-9);
    assert.ok(Math.abs(res.body.creditUsd - 0.125) < 1e-9);
    assert.ok(Math.abs(res.body.balanceUsd - 99.875) < 1e-9);
    assert.equal(usageState.debitParams.creditMarkup, 1.25);
    assert.equal(usageState.debitParams.cycleId, "sub_1:2025");
  });

  it("reports success on an idempotent replay", async () => {
    usageState.decision = {
      stripeCustomerId: "cus_1",
      balanceUsd: 0.125,
      creditMarkup: 1.25,
      cycleId: "sub_1:2025",
    };
    usageState.debitResult = {
      creditDebitMicros: 125000n,
      balanceAfterMicros: 0n,
      applied: false,
    };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: 0.2, idempotencyKey: "led1" }),
    );
    assert.equal(res.status, 200);
    assert.equal(res.body.reported, true);
    assert.equal(res.body.applied, false);
    assert.ok(Math.abs(res.body.creditUsd - 0.125) < 1e-9);
    assert.equal(res.body.balanceUsd, 0);
  });

  it("rejects an invalid amount", async () => {
    usageState.decision = { stripeCustomerId: "cus_1" };
    const res = await usageRoute.POST(
      jsonRequest({ userId: "u1", amountUsd: "nope", idempotencyKey: "k" }),
    );
    assert.equal(res.status, 400);
  });
});
