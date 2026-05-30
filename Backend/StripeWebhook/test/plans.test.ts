import assert from "node:assert/strict";
import { test } from "node:test";
import type Stripe from "stripe";
import type { WebhookConfig } from "../src/config.js";
import {
  getCustomerId,
  getPlanByPriceId,
  getSubscriptionPeriodEnd,
  resolveGrantExpiry,
  resolveSubscriptionPlan,
} from "../src/plans.js";

const config: WebhookConfig = {
  stripeSecretKey: "sk_test",
  stripeWebhookSecret: "whsec_test",
  databaseUrl: "postgres://localhost/test",
  overagePriceId: "price_overage",
  signatureToleranceSeconds: 300,
  gcpProjectId: "test-project",
  firestoreDatabaseId: "(default)",
  idempotencyCollection: "stripe_webhook_events",
  idempotencyTtlSeconds: 30 * 24 * 60 * 60,
  plans: [
    { slug: "free", name: "Hobby", includedCredits: 5, stripePriceId: "price_free" },
    { slug: "pro", name: "Pro", includedCredits: 20, stripePriceId: "price_pro" },
    { slug: "power", name: "Power", includedCredits: 50, stripePriceId: "price_power" },
  ],
};

function subscriptionWith(priceIds: string[], periodEnd?: number): Stripe.Subscription {
  return {
    id: "sub_123",
    customer: "cus_123",
    items: {
      data: priceIds.map((id, index) => ({
        id: `si_${index}`,
        price: { id },
        current_period_end: periodEnd,
      })),
    },
  } as unknown as Stripe.Subscription;
}

test("getPlanByPriceId returns matching plan", () => {
  const plan = getPlanByPriceId(config, "price_pro");
  assert.equal(plan?.slug, "pro");
});

test("getPlanByPriceId returns null for unknown price", () => {
  assert.equal(getPlanByPriceId(config, "price_unknown"), null);
});

test("resolveSubscriptionPlan ignores overage line item", () => {
  const subscription = subscriptionWith(["price_overage", "price_power"]);
  const plan = resolveSubscriptionPlan(config, subscription);
  assert.equal(plan?.slug, "power");
});

test("resolveSubscriptionPlan returns null when no plan price present", () => {
  const subscription = subscriptionWith(["price_overage"]);
  assert.equal(resolveSubscriptionPlan(config, subscription), null);
});

test("getSubscriptionPeriodEnd converts seconds to date", () => {
  const subscription = subscriptionWith(["price_pro"], 1_900_000_000);
  const periodEnd = getSubscriptionPeriodEnd(subscription);
  assert.equal(periodEnd?.getTime(), 1_900_000_000 * 1000);
});

test("getSubscriptionPeriodEnd returns null when missing", () => {
  const subscription = subscriptionWith(["price_pro"]);
  assert.equal(getSubscriptionPeriodEnd(subscription), null);
});

test("getCustomerId handles string and object", () => {
  assert.equal(getCustomerId("cus_abc"), "cus_abc");
  assert.equal(
    getCustomerId({ id: "cus_def" } as unknown as Stripe.Customer),
    "cus_def"
  );
  assert.equal(getCustomerId(null), null);
});

test("resolveGrantExpiry uses period end when available", () => {
  const periodEnd = new Date("2030-01-01T00:00:00.000Z");
  assert.equal(resolveGrantExpiry(periodEnd).getTime(), periodEnd.getTime());
});

test("resolveGrantExpiry falls back to ~30 days out", () => {
  const before = Date.now();
  const expiry = resolveGrantExpiry(null).getTime();
  const after = Date.now();
  const windowMs = 30 * 24 * 60 * 60 * 1000;
  assert.ok(expiry >= before + windowMs - 1000);
  assert.ok(expiry <= after + windowMs + 1000);
});
