import { SignJWT } from "jose";

const SERVICE_TOKEN_TTL_SECONDS = 30;

export const EPHEMERAL_USER_TOKEN_HEADER = "X-Parashell-User-Token";

export async function mintEphemeralServiceToken(sub: string): Promise<string> {
  const secret = process.env.EPHEMERAL_JWT_SECRET;
  if (!secret) {
    throw new Error("EPHEMERAL_JWT_SECRET is not set in the environment");
  }

  const key = new TextEncoder().encode(secret);
  const issuer = process.env.EPHEMERAL_JWT_ISSUER?.trim() || "agentui";
  const audience = process.env.EPHEMERAL_JWT_AUDIENCE?.trim() || "ephemeral";
  const now = Math.floor(Date.now() / 1000);

  return new SignJWT({})
    .setProtectedHeader({ alg: "HS256", typ: "JWT" })
    .setSubject(sub)
    .setIssuer(issuer)
    .setAudience(audience)
    .setIssuedAt(now)
    .setExpirationTime(now + SERVICE_TOKEN_TTL_SECONDS)
    .sign(key);
}
