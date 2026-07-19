import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { loadTsModule } from "./support/load-ts-module.mjs";

const state = {
  result: null,
  shouldThrow: false,
};

const route = loadTsModule(
  "accountDashboard/app/api/settings/overages/settle/route.ts",
  {
    "next/server": {
      NextResponse: {
        json: (body, init) => ({ body, status: init?.status ?? 200 }),
      },
    },
    "@workos-inc/authkit-nextjs": {
      withAuth: async () => ({ user: { id: "u1" } }),
    },
    "@/lib/rate-limit": {
      enforceUserRateLimit: async () => null,
    },
    "@/lib/overage-settlement": {
      createOverageSettlement: async () => {
        if (state.shouldThrow) {
          throw new Error("stripe down");
        }
        return state.result;
      },
    },
  },
);

describe("settle overage route", () => {
  beforeEach(() => {
    state.result = null;
    state.shouldThrow = false;
  });

  it("returns the issued invoice details", async () => {
    state.result = {
      status: "issued",
      invoiceId: "in_1",
      amountDueUsd: 7,
      hostedInvoiceUrl: "https://pay.stripe.test/in_1",
      paid: true,
    };
    const res = await route.POST();
    assert.equal(res.status, 200);
    assert.equal(res.body.status, "issued");
    assert.equal(res.body.amountDueUsd, 7);
    assert.equal(res.body.paid, true);
  });

  it("returns 200 for a pending settlement", async () => {
    state.result = { status: "pending", invoiceId: "in_1" };
    const res = await route.POST();
    assert.equal(res.status, 200);
    assert.equal(res.body.status, "pending");
  });

  it("returns 200 when there is nothing to settle", async () => {
    state.result = { status: "nothing_to_settle" };
    const res = await route.POST();
    assert.equal(res.status, 200);
    assert.equal(res.body.status, "nothing_to_settle");
  });

  it("maps unavailable no_account to 400", async () => {
    state.result = { status: "unavailable", reason: "no_account" };
    const res = await route.POST();
    assert.equal(res.status, 400);
    assert.equal(res.body.reason, "no_account");
  });

  it("returns 500 when settlement throws", async () => {
    state.shouldThrow = true;
    const res = await route.POST();
    assert.equal(res.status, 500);
  });
});
