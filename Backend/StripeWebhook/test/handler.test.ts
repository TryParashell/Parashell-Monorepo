import assert from "node:assert/strict";
import { Buffer } from "node:buffer";
import { test, beforeEach, afterEach } from "node:test";
import { handleWebhook } from "../src/handler.js";
import { resetConfigCache } from "../src/config.js";
import { resetStripeCache } from "../src/stripe.js";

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
  resetStripeCache();
});

afterEach(() => {
  for (const key of ENV_KEYS) {
    const value = snapshot[key];
    if (value === undefined) {
      delete process.env[key];
    } else {
      process.env[key] = value;
    }
  }
  resetConfigCache();
  resetStripeCache();
});

test("returns 400 when stripe-signature is null", async () => {
  const result = await handleWebhook(Buffer.from("{}", "utf8"), null);
  assert.equal(result.statusCode, 400);
});

test("returns 400 when body is null", async () => {
  const result = await handleWebhook(null, "t=1,v1=abc");
  assert.equal(result.statusCode, 400);
});

test("returns 400 when body is empty", async () => {
  const result = await handleWebhook(Buffer.alloc(0), "t=1,v1=abc");
  assert.equal(result.statusCode, 400);
});

test("returns 400 when signature is invalid", async () => {
  const result = await handleWebhook(
    Buffer.from(JSON.stringify({ id: "evt_1", type: "invoice.paid" }), "utf8"),
    "t=1,v1=deadbeef"
  );
  assert.equal(result.statusCode, 400);
});
