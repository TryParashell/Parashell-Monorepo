import type { Buffer } from "node:buffer";
import Stripe from "stripe";
import { loadConfig } from "./config.js";
import { getStripe } from "./stripe.js";
import { claimEvent, releaseEvent } from "./idempotency.js";
import { HANDLED_EVENT_TYPES, processEvent } from "./processor.js";
import { logger } from "./logger.js";

export interface WebhookResult {
  statusCode: number;
  body: Record<string, unknown>;
}

export async function handleWebhook(
  rawBody: Buffer | null,
  signature: string | null
): Promise<WebhookResult> {
  let config;
  try {
    config = loadConfig();
  } catch (err) {
    logger.error("config_load_failed", { error: err as Error });
    return { statusCode: 500, body: { error: "Server misconfigured" } };
  }

  if (signature === null) {
    logger.warn("missing_signature_header");
    return {
      statusCode: 400,
      body: { error: "Missing stripe-signature header" },
    };
  }

  if (rawBody === null || rawBody.length === 0) {
    logger.warn("missing_request_body");
    return { statusCode: 400, body: { error: "Missing request body" } };
  }

  const stripe = getStripe();
  let stripeEvent: Stripe.Event;
  try {
    stripeEvent = await stripe.webhooks.constructEventAsync(
      rawBody,
      signature,
      config.stripeWebhookSecret,
      config.signatureToleranceSeconds
    );
  } catch (err) {
    logger.warn("signature_verification_failed", { error: err as Error });
    return { statusCode: 400, body: { error: "Signature verification failed" } };
  }

  if (!HANDLED_EVENT_TYPES.has(stripeEvent.type)) {
    return { statusCode: 200, body: { received: true, ignored: true } };
  }

  let claimed: boolean;
  try {
    claimed = await claimEvent(stripeEvent.id, stripeEvent.type);
  } catch (err) {
    logger.error("event_claim_failed", {
      error: err as Error,
      eventId: stripeEvent.id,
    });
    return { statusCode: 500, body: { error: "Failed to record event" } };
  }

  if (!claimed) {
    logger.info("event_deduplicated", { eventId: stripeEvent.id });
    return { statusCode: 200, body: { received: true, deduplicated: true } };
  }

  try {
    await processEvent(config, stripeEvent);
  } catch (err) {
    logger.error("event_processing_failed", {
      error: err as Error,
      eventId: stripeEvent.id,
      eventType: stripeEvent.type,
    });
    try {
      await releaseEvent(stripeEvent.id);
    } catch (releaseErr) {
      logger.error("event_release_failed", {
        error: releaseErr as Error,
        eventId: stripeEvent.id,
      });
    }
    return { statusCode: 500, body: { error: "Event processing failed" } };
  }

  logger.info("event_processed", {
    eventId: stripeEvent.id,
    eventType: stripeEvent.type,
  });
  return { statusCode: 200, body: { received: true } };
}
