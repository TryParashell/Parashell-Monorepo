import assert from "node:assert/strict";
import { test, beforeEach, afterEach, mock } from "node:test";
import { DynamoDBDocumentClient } from "@aws-sdk/lib-dynamodb";
import { ConditionalCheckFailedException } from "@aws-sdk/client-dynamodb";
import { claimEvent, releaseEvent, resetIdempotencyClient } from "../src/idempotency.js";
import { resetConfigCache } from "../src/config.js";

const ENV_KEYS = [
  "STRIPE_SECRET_KEY",
  "STRIPE_WEBHOOK_SECRET",
  "DATABASE_URL",
  "IDEMPOTENCY_TABLE_NAME",
  "STRIPE_PRO_PRICE_ID",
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
  process.env.IDEMPOTENCY_TABLE_NAME = "test-idempotency";
  process.env.STRIPE_PRO_PRICE_ID = "price_pro";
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

test("claimEvent returns true on a fresh put", async () => {
  const sendMock = mock.method(
    DynamoDBDocumentClient.prototype,
    "send",
    async () => ({})
  );

  const claimed = await claimEvent("evt_new", "invoice.paid");
  assert.equal(claimed, true);
  assert.equal(sendMock.mock.callCount(), 1);

  const command = sendMock.mock.calls[0]?.arguments[0] as {
    input: { ConditionExpression?: string; Item?: Record<string, unknown> };
  };
  assert.equal(
    command.input.ConditionExpression,
    "attribute_not_exists(event_id)"
  );
  assert.equal(command.input.Item?.event_id, "evt_new");
  assert.ok(typeof command.input.Item?.expires_at === "number");
});

test("claimEvent returns false when the event already exists", async () => {
  mock.method(DynamoDBDocumentClient.prototype, "send", async () => {
    throw new ConditionalCheckFailedException({
      message: "exists",
      $metadata: {},
    });
  });

  const claimed = await claimEvent("evt_dup", "invoice.paid");
  assert.equal(claimed, false);
});

test("claimEvent rethrows unexpected errors", async () => {
  mock.method(DynamoDBDocumentClient.prototype, "send", async () => {
    throw new Error("throttled");
  });

  await assert.rejects(() => claimEvent("evt_err", "invoice.paid"), /throttled/);
});

test("releaseEvent issues a delete for the event id", async () => {
  const sendMock = mock.method(
    DynamoDBDocumentClient.prototype,
    "send",
    async () => ({})
  );

  await releaseEvent("evt_release");
  assert.equal(sendMock.mock.callCount(), 1);

  const command = sendMock.mock.calls[0]?.arguments[0] as {
    input: { Key?: Record<string, unknown> };
  };
  assert.equal(command.input.Key?.event_id, "evt_release");
});
