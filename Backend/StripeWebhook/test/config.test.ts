import assert from "node:assert/strict";
import { test, beforeEach, afterEach } from "node:test";
import { loadConfig, resetConfigCache } from "../src/config.js";

const ENV_KEYS = [
  "STRIPE_SECRET_KEY",
  "STRIPE_WEBHOOK_SECRET",
  "DATABASE_URL",
  "IDEMPOTENCY_TABLE_NAME",
  "IDEMPOTENCY_TTL_SECONDS",
  "STRIPE_OVERAGE_PRICE_ID",
  "STRIPE_FREE_PRICE_ID",
  "STRIPE_PRO_PRICE_ID",
  "STRIPE_POWER_PRICE_ID",
  "STRIPE_ULTRA_PRICE_ID",
  "STRIPE_SIGNATURE_TOLERANCE_SECONDS",
] as const;

let snapshot: Record<string, string | undefined> = {};

beforeEach(() => {
  snapshot = {};
  for (const key of ENV_KEYS) {
    snapshot[key] = process.env[key];
    delete process.env[key];
  }
  resetConfigCache();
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
});

function setBaseEnv(): void {
  process.env.STRIPE_SECRET_KEY = "sk_test_123";
  process.env.STRIPE_WEBHOOK_SECRET = "whsec_123";
  process.env.DATABASE_URL = "postgres://localhost/test";
  process.env.IDEMPOTENCY_TABLE_NAME = "test-idempotency";
  process.env.STRIPE_PRO_PRICE_ID = "price_pro";
}

test("loadConfig throws when STRIPE_SECRET_KEY missing", () => {
  process.env.STRIPE_WEBHOOK_SECRET = "whsec_123";
  process.env.DATABASE_URL = "postgres://localhost/test";
  process.env.IDEMPOTENCY_TABLE_NAME = "test-idempotency";
  process.env.STRIPE_PRO_PRICE_ID = "price_pro";
  assert.throws(() => loadConfig(), /STRIPE_SECRET_KEY/);
});

test("loadConfig throws when no plan price configured", () => {
  process.env.STRIPE_SECRET_KEY = "sk_test_123";
  process.env.STRIPE_WEBHOOK_SECRET = "whsec_123";
  process.env.DATABASE_URL = "postgres://localhost/test";
  process.env.IDEMPOTENCY_TABLE_NAME = "test-idempotency";
  assert.throws(() => loadConfig(), /No plan price IDs configured/);
});

test("loadConfig throws when IDEMPOTENCY_TABLE_NAME missing", () => {
  process.env.STRIPE_SECRET_KEY = "sk_test_123";
  process.env.STRIPE_WEBHOOK_SECRET = "whsec_123";
  process.env.DATABASE_URL = "postgres://localhost/test";
  process.env.STRIPE_PRO_PRICE_ID = "price_pro";
  assert.throws(() => loadConfig(), /IDEMPOTENCY_TABLE_NAME/);
});

test("loadConfig builds plans from configured price ids", () => {
  setBaseEnv();
  process.env.STRIPE_FREE_PRICE_ID = "price_free";
  const config = loadConfig();
  const slugs = config.plans.map((p) => p.slug).sort();
  assert.deepEqual(slugs, ["free", "pro"]);
  assert.equal(config.signatureToleranceSeconds, 300);
});

test("loadConfig rejects invalid tolerance", () => {
  setBaseEnv();
  process.env.STRIPE_SIGNATURE_TOLERANCE_SECONDS = "0";
  assert.throws(() => loadConfig(), /STRIPE_SIGNATURE_TOLERANCE_SECONDS/);
});

test("loadConfig rejects too-short idempotency ttl", () => {
  setBaseEnv();
  process.env.IDEMPOTENCY_TTL_SECONDS = "60";
  assert.throws(() => loadConfig(), /IDEMPOTENCY_TTL_SECONDS/);
});

test("loadConfig defaults idempotency ttl to 30 days", () => {
  setBaseEnv();
  const config = loadConfig();
  assert.equal(config.idempotencyTtlSeconds, 30 * 24 * 60 * 60);
  assert.equal(config.idempotencyTableName, "test-idempotency");
});

test("loadConfig caches result", () => {
  setBaseEnv();
  const first = loadConfig();
  const second = loadConfig();
  assert.equal(first, second);
});
