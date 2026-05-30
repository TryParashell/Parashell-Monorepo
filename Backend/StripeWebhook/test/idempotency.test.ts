import assert from "node:assert/strict";
import { test, beforeEach, afterEach, mock } from "node:test";
import { Firestore } from "@google-cloud/firestore";
import {
  claimEvent,
  releaseEvent,
  resetIdempotencyClient,
} from "../src/idempotency.js";
import { resetConfigCache } from "../src/config.js";

const ENV_KEYS = [
  "STRIPE_SECRET_KEY",
  "STRIPE_WEBHOOK_SECRET",
  "DATABASE_URL",
  "GCP_PROJECT_ID",
  "STRIPE_FREE_PRICE_ID",
  "STRIPE_PRO_PRICE_ID",
  "STRIPE_POWER_PRICE_ID",
  "STRIPE_ULTRA_PRICE_ID",
  "STRIPE_OVERAGE_PRICE_ID",
] as const;

let snapshot: Record<string, string | undefined> = {};

beforeEach(() => {
  snapshot = {};
  for (const key of ENV_KEYS) {
    snapshot[key] = process.env[key];
  }
  process.env.STRIPE_SECRET_KEY = "sk_test_123";
  process.env.STRIPE_WEBHOOK_SECRET = "whsec_123";
  process.env.DATABASE_URL = "postgres://localhost/test";
  process.env.GCP_PROJECT_ID = "test-project";
  process.env.STRIPE_FREE_PRICE_ID = "price_free";
  process.env.STRIPE_PRO_PRICE_ID = "price_pro";
  process.env.STRIPE_POWER_PRICE_ID = "price_power";
  process.env.STRIPE_ULTRA_PRICE_ID = "price_ultra";
  process.env.STRIPE_OVERAGE_PRICE_ID = "price_overage";
  resetConfigCache();
  resetIdempotencyClient();
});

afterEach(() => {
  mock.restoreAll();
  for (const key of ENV_KEYS) {
    const value = snapshot[key];
    if (value === undefined) {
      delete process.env[key];
    } else {
      process.env[key] = value;
    }
  }
  resetConfigCache();
  resetIdempotencyClient();
});

interface CapturedCreate {
  data: Record<string, unknown>;
}

function stubFirestore(options: {
  existing: boolean;
  captured?: CapturedCreate;
}): void {
  const docRef = { id: "doc" };

  mock.method(Firestore.prototype, "collection", () => ({
    doc: () => docRef,
  }));

  mock.method(
    Firestore.prototype,
    "runTransaction",
    async (updateFn: (tx: unknown) => Promise<boolean>) => {
      const tx = {
        get: async () => ({ exists: options.existing }),
        create: (_ref: unknown, data: Record<string, unknown>) => {
          if (options.captured) {
            options.captured.data = data;
          }
        },
      };
      return updateFn(tx);
    }
  );
}

test("claimEvent returns true and writes ttl when event is fresh", async () => {
  const captured: CapturedCreate = { data: {} };
  stubFirestore({ existing: false, captured });

  const claimed = await claimEvent("evt_new", "invoice.paid");
  assert.equal(claimed, true);
  assert.equal(captured.data.event_id, "evt_new");
  assert.equal(captured.data.event_type, "invoice.paid");
  assert.ok(captured.data.expires_at);
  assert.ok(captured.data.processed_at);
});

test("claimEvent returns false when the event already exists", async () => {
  stubFirestore({ existing: true });

  const claimed = await claimEvent("evt_dup", "invoice.paid");
  assert.equal(claimed, false);
});

test("claimEvent rethrows unexpected transaction errors", async () => {
  mock.method(Firestore.prototype, "collection", () => ({
    doc: () => ({ id: "doc" }),
  }));
  mock.method(Firestore.prototype, "runTransaction", async () => {
    throw new Error("unavailable");
  });

  await assert.rejects(
    () => claimEvent("evt_err", "invoice.paid"),
    /unavailable/
  );
});

test("releaseEvent deletes the document for the event id", async () => {
  const deleteMock = mock.fn(async () => ({}));
  const docMock = mock.fn(() => ({ delete: deleteMock }));
  mock.method(Firestore.prototype, "collection", () => ({
    doc: docMock,
  }));

  await releaseEvent("evt_release");
  assert.equal(deleteMock.mock.callCount(), 1);
  assert.equal(docMock.mock.calls[0]?.arguments[0], "evt_release");
});
