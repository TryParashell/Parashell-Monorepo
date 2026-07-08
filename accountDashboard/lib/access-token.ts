import { createRemoteJWKSet, jwtVerify, type JWTPayload } from "jose";

type JwkSet = ReturnType<typeof createRemoteJWKSet>;

let cachedJwks: JwkSet | null = null;

function resolveJwksUrl(): string {
  const explicit = process.env.WORKOS_JWKS_URL?.trim();
  if (explicit) {
    return explicit;
  }

  const clientId = process.env.WORKOS_CLIENT_ID?.trim();
  if (!clientId) {
    throw new Error("WORKOS_CLIENT_ID is not set in the environment");
  }

  return `https://api.workos.com/sso/jwks/${clientId}`;
}

function getJwks(): JwkSet {
  if (cachedJwks) {
    return cachedJwks;
  }

  cachedJwks = createRemoteJWKSet(new URL(resolveJwksUrl()));
  return cachedJwks;
}

export function extractBearerToken(header: string | null): string | null {
  if (!header) {
    return null;
  }
  const match = /^Bearer\s+(\S+)$/i.exec(header.trim());
  return match ? match[1] : null;
}

export async function verifyWorkosAccessToken(
  token: string,
): Promise<JWTPayload | null> {
  const jwks = getJwks();
  try {
    const { payload } = await jwtVerify(token, jwks);
    return payload;
  } catch {
    return null;
  }
}
