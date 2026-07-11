import { timingSafeEqual } from "node:crypto";

const SECRET_HEADER = "x-internal-billing-secret";

export function verifyInternalSecret(request: Request): boolean {
  const expected = process.env.INTERNAL_BILLING_SECRET?.trim();
  if (!expected) {
    return false;
  }

  const provided = request.headers.get(SECRET_HEADER)?.trim();
  if (!provided) {
    return false;
  }

  const expectedBytes = Buffer.from(expected, "utf8");
  const providedBytes = Buffer.from(provided, "utf8");
  if (expectedBytes.length !== providedBytes.length) {
    return false;
  }

  return timingSafeEqual(expectedBytes, providedBytes);
}
