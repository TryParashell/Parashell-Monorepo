import { Buffer } from "node:buffer";
import type {
  APIGatewayProxyEventV2,
  APIGatewayProxyResultV2,
} from "aws-lambda";
import Stripe from "stripe";
import { loadConfig } from "./config.js";
import { getStripe } from "./stripe.js";
import { claimEvent, releaseEvent } from "./idempotency.js";
import { HANDLED_EVENT_TYPES, processEvent } from "./processor.js";
import { logger } from "./logger.js";

const STRIPE_SIGNATURE_HEADER = "stripe-signature";

function jsonResponse(
  statusCode: number,
  body: Record<string, unknown>
): APIGatewayProxyResultV2 {
  return {
    statusCode,
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  };
}

function getHeader(
  headers: APIGatewayProxyEventV2["headers"],
  name: string
): string | null {
  if (!headers) {
    return null;
  }
  const target = name.toLowerCase();
  for (const [key, value] of Object.entries(headers)) {
    if (key.toLowerCase() === target && typeof value === "string") {
      return value;
    }
  }
  return null;
}

function getRawBody(event: APIGatewayProxyEventV2): Buffer | null {
  if (typeof event.body !== "string") {
    return null;
  }
  if (event.isBase64Encoded) {
    return Buffer.from(event.body, "base64");
  }
  return Buffer.from(event.body, "utf8");
}

export async function handler(
  event: APIGatewayProxyEventV2
): Promise<APIGatewayProxyResultV2> {
  let config;
  try {
    config = loadConfig();
  } catch (err) {
    logger.error("config_load_failed", { error: err as Error });
    return jsonResponse(500, { error: "Server misconfigured" });
  }

  const signature = getHeader(event.headers, STRIPE_SIGNATURE_HEADER);
  if (signature === null) {
    logger.warn("missing_signature_header");
    return jsonResponse(400, { error: "Missing stripe-signature header" });
  }

  const rawBody = getRawBody(event);
  if (rawBody === null) {
    logger.warn("missing_request_body");
    return jsonResponse(400, { error: "Missing request body" });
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
    return jsonResponse(400, { error: "Signature verification failed" });
  }

  if (!HANDLED_EVENT_TYPES.has(stripeEvent.type)) {
    return jsonResponse(200, { received: true, ignored: true });
  }

  let claimed: boolean;
  try {
    claimed = await claimEvent(stripeEvent.id, stripeEvent.type);
  } catch (err) {
    logger.error("event_claim_failed", {
      error: err as Error,
      eventId: stripeEvent.id,
    });
    return jsonResponse(500, { error: "Failed to record event" });
  }

  if (!claimed) {
    logger.info("event_deduplicated", { eventId: stripeEvent.id });
    return jsonResponse(200, { received: true, deduplicated: true });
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
    return jsonResponse(500, { error: "Event processing failed" });
  }

  logger.info("event_processed", {
    eventId: stripeEvent.id,
    eventType: stripeEvent.type,
  });
  return jsonResponse(200, { received: true });
}
