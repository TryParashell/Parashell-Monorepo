import assert from "node:assert/strict";
import { test, beforeEach, afterEach } from "node:test";
import { loadConfig, resetConfigCache } from "../src/config.js";

const ENV_KEYS = [
  "STRIPE_SECRET_KEY",
  "STRIPE_WEBHOOK_SECRET",
  "DATABASE_URL",
  "GCP_PROJECT_ID",
  "GOOGLE_CLOUD_PROJECT",
  "GCLOUD_PROJECT",
  "FIRESTORE_DATABASE_ID",
  "IDEMPOTENCY_COLLECTION",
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
  process.env.GCP_PROJECT_ID = "test-project";
  process.env.STRIPE_FREE_PRICE_ID = "price_free";
  process.env.STRIPE_PRO_PRICE_ID = "price_pro";
  process.env.STRIPE_POWER_PRICE_ID = "price_power";
  process.env.STRIPE_ULTRA_PRICE_ID = "price_ultra";
  process.env.STRIPE_OVERAGE_PRICE_ID = "price_overage";
}

test("loadConfig throws when STRIPE_SECRET_KEY missing", () => {
  setBaseEnv();
  delete process.env.STRIPE_SECRET_KEY;
  assert.throws(() => loadConfig(), /STRIPE_SECRET_KEY/);
});

test("loadConfig throws when any plan price id is missing", () => {
  setBaseEnv();
  delete process.env.STRIPE_ULTRA_PRICE_ID;
  assert.throws(() => loadConfig(), /STRIPE_ULTRA_PRICE_ID/);
});

test("loadConfig throws when overage price id is missing", () => {
  setBaseEnv();
  delete process.env.STRIPE_OVERAGE_PRICE_ID;
  assert.throws(() => loadConfig(), /STRIPE_OVERAGE_PRICE_ID/);
});

test("loadConfig throws when GCP project id missing", () => {
  setBaseEnv();
  delete process.env.GCP_PROJECT_ID;
  assert.throws(() => loadConfig(), /GCP_PROJECT_ID/);
});

test("loadConfig accepts GOOGLE_CLOUD_PROJECT as project id fallback", () => {
  setBaseEnv();
  delete process.env.GCP_PROJECT_ID;
  process.env.GOOGLE_CLOUD_PROJECT = "fallback-project";
  const config = loadConfig();
  assert.equal(config.gcpProjectId, "fallback-project");
});

test("loadConfig builds all four plans from configured price ids", () => {
  setBaseEnv();
  const config = loadConfig();
  const slugs = config.plans.map((p) => p.slug).sort();
  assert.deepEqual(slugs, ["free", "power", "pro", "ultra"]);
  assert.equal(config.overagePriceId, "price_overage");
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

test("loadConfig defaults idempotency settings", () => {
  setBaseEnv();
  const config = loadConfig();
  assert.equal(config.idempotencyTtlSeconds, 30 * 24 * 60 * 60);
  assert.equal(config.idempotencyCollection, "stripe_webhook_events");
  assert.equal(config.firestoreDatabaseId, "(default)");
});

test("loadConfig honors custom firestore settings", () => {
  setBaseEnv();
  process.env.FIRESTORE_DATABASE_ID = "billing";
  process.env.IDEMPOTENCY_COLLECTION = "events";
  const config = loadConfig();
  assert.equal(config.firestoreDatabaseId, "billing");
  assert.equal(config.idempotencyCollection, "events");
});

test("loadConfig caches result", () => {
  setBaseEnv();
  const first = loadConfig();
  const second = loadConfig();
  assert.equal(first, second);
});
