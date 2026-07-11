import { describe, it } from "node:test";
import assert from "node:assert/strict";

import {
  INSUFFICIENT_CREDITS_MARKER,
  DEFAULT_CREDIT_MESSAGE,
  isInsufficientCreditsError,
  stripCreditMarker,
  extractCreditMessage,
} from "../../lib/billing-error";

describe("isInsufficientCreditsError", () => {
  it("detects a 402 status code", () => {
    assert.equal(isInsufficientCreditsError({ statusCode: 402 }), true);
    assert.equal(isInsufficientCreditsError({ status: 402 }), true);
  });

  it("detects the stream marker in a string", () => {
    assert.equal(
      isInsufficientCreditsError(
        `${INSUFFICIENT_CREDITS_MARKER}out of credits`,
      ),
      true,
    );
  });

  it("detects the insufficient_credits code in a string", () => {
    assert.equal(
      isInsufficientCreditsError("error: insufficient_credits"),
      true,
    );
  });

  it("detects the code inside a JSON responseBody", () => {
    assert.equal(
      isInsufficientCreditsError({
        statusCode: 500,
        responseBody: JSON.stringify({
          error: { code: "insufficient_credits" },
        }),
      }),
      true,
    );
    assert.equal(
      isInsufficientCreditsError({
        responseBody: JSON.stringify({
          error: { type: "insufficient_credits" },
        }),
      }),
      true,
    );
  });

  it("returns false for unrelated errors", () => {
    assert.equal(
      isInsufficientCreditsError({
        statusCode: 500,
        message: "server exploded",
      }),
      false,
    );
    assert.equal(isInsufficientCreditsError("just a normal error"), false);
    assert.equal(
      isInsufficientCreditsError({
        statusCode: 500,
        responseBody: "not json at all",
      }),
      false,
    );
  });

  it("returns false for null, undefined, and empty", () => {
    assert.equal(isInsufficientCreditsError(null), false);
    assert.equal(isInsufficientCreditsError(undefined), false);
    assert.equal(isInsufficientCreditsError(0), false);
  });
});

describe("stripCreditMarker", () => {
  it("removes the marker prefix and trims", () => {
    assert.equal(
      stripCreditMarker(
        `${INSUFFICIENT_CREDITS_MARKER}  You are out of credits.`,
      ),
      "You are out of credits.",
    );
  });

  it("leaves an unmarked message untouched", () => {
    assert.equal(stripCreditMarker("Regular message"), "Regular message");
  });
});

describe("extractCreditMessage", () => {
  it("prefers the provider message in a JSON responseBody", () => {
    const message = extractCreditMessage({
      statusCode: 402,
      responseBody: JSON.stringify({
        error: { message: "No credits remaining." },
      }),
    });
    assert.equal(message, "No credits remaining.");
  });

  it("uses a marked message body when present", () => {
    const message = extractCreditMessage({
      message: `${INSUFFICIENT_CREDITS_MARKER}Please upgrade to continue.`,
    });
    assert.equal(message, "Please upgrade to continue.");
  });

  it("falls back to the default for a marker-only message", () => {
    assert.equal(
      extractCreditMessage({ message: INSUFFICIENT_CREDITS_MARKER }),
      DEFAULT_CREDIT_MESSAGE,
    );
  });

  it("falls back to the default when nothing usable is present", () => {
    assert.equal(extractCreditMessage({}), DEFAULT_CREDIT_MESSAGE);
    assert.equal(extractCreditMessage(null), DEFAULT_CREDIT_MESSAGE);
  });
});
