import assert from "node:assert/strict";
import { test, beforeEach, afterEach } from "node:test";
import type { APIGatewayProxyEventV2 } from "aws-lambda";
import { handler } from "../src/handler.js";
import { resetConfigCache } from "../src/config.js";
import { resetStripeCache } from "../src/stripe.js";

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

function baseEvent(
  overrides: Partial<APIGatewayProxyEventV2>
): APIGatewayProxyEventV2 {
  return {
    version: "2.0",
    routeKey: "$default",
    rawPath: "/",
    rawQueryString: "",
    headers: {},
    requestContext: {} as APIGatewayProxyEventV2["requestContext"],
    isBase64Encoded: false,
    ...overrides,
  } as APIGatewayProxyEventV2;
}

function statusOf(result: Awaited<ReturnType<typeof handler>>): number {
  if (typeof result === "object" && result !== null && "statusCode" in result) {
    return result.statusCode as number;
  }
  throw new Error("Expected a structured response");
}

test("returns 400 when stripe-signature header missing", async () => {
  const result = await handler(
    baseEvent({ body: "{}", headers: {} })
  );
  assert.equal(statusOf(result), 400);
});

test("returns 400 when body missing", async () => {
  const result = await handler(
    baseEvent({ headers: { "stripe-signature": "t=1,v1=abc" } })
  );
  assert.equal(statusOf(result), 400);
});

test("returns 400 when signature invalid", async () => {
  const result = await handler(
    baseEvent({
      body: JSON.stringify({ id: "evt_1", type: "invoice.paid" }),
      headers: { "stripe-signature": "t=1,v1=deadbeef" },
    })
  );
  assert.equal(statusOf(result), 400);
});

test("header lookup is case-insensitive", async () => {
  const result = await handler(
    baseEvent({
      body: "{}",
      headers: { "Stripe-Signature": "t=1,v1=deadbeef" },
    })
  );
  assert.equal(statusOf(result), 400);
});
