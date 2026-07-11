export const INSUFFICIENT_CREDITS_MARKER = "__PARASHELL_INSUFFICIENT_CREDITS__";

export const DEFAULT_CREDIT_MESSAGE =
  "You've used all of your Parashell credits. Upgrade your plan or enable usage overages to keep going.";

type UnknownRecord = Record<string, unknown>;

function isRecord(value: unknown): value is UnknownRecord {
  return typeof value === "object" && value !== null;
}

function textIndicatesCredits(text: string): boolean {
  return (
    text.includes(INSUFFICIENT_CREDITS_MARKER) ||
    text.includes("insufficient_credits")
  );
}

export function isInsufficientCreditsError(error: unknown): boolean {
  if (!error) {
    return false;
  }
  if (typeof error === "string") {
    return textIndicatesCredits(error);
  }
  if (isRecord(error)) {
    const status = error.statusCode ?? error.status;
    if (status === 402) {
      return true;
    }
    for (const key of ["message", "responseBody"]) {
      const value = error[key];
      if (typeof value === "string" && textIndicatesCredits(value)) {
        return true;
      }
    }
    if (typeof error.responseBody === "string") {
      try {
        const parsed = JSON.parse(error.responseBody);
        if (isRecord(parsed) && isRecord(parsed.error)) {
          const code = parsed.error.code ?? parsed.error.type;
          if (code === "insufficient_credits") {
            return true;
          }
        }
      } catch {
        void error;
      }
    }
  }
  return false;
}

export function stripCreditMarker(message: string): string {
  if (message.startsWith(INSUFFICIENT_CREDITS_MARKER)) {
    return message.slice(INSUFFICIENT_CREDITS_MARKER.length).trim();
  }
  return message;
}

export function extractCreditMessage(error: unknown): string {
  if (isRecord(error) && typeof error.responseBody === "string") {
    try {
      const parsed = JSON.parse(error.responseBody);
      if (isRecord(parsed) && isRecord(parsed.error)) {
        const message = parsed.error.message;
        if (typeof message === "string" && message.trim().length > 0) {
          return message.trim();
        }
      }
    } catch {
      void error;
    }
  }
  if (isRecord(error) && typeof error.message === "string") {
    const stripped = stripCreditMarker(error.message).trim();
    if (stripped.length > 0 && !textIndicatesCredits(stripped)) {
      return stripped;
    }
  }
  return DEFAULT_CREDIT_MESSAGE;
}
