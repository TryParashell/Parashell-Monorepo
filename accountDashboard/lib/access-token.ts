import { getWorkOS } from "@workos-inc/authkit-nextjs";
import { createRemoteJWKSet, jwtVerify, type JWTPayload } from "jose";

type JwkSet = ReturnType<typeof createRemoteJWKSet>;

let cachedJwks: JwkSet | null = null;

function getJwks(): JwkSet {
  if (cachedJwks) {
    return cachedJwks;
  }

  const clientId = process.env.WORKOS_CLIENT_ID;
  if (!clientId) {
    throw new Error("WORKOS_CLIENT_ID is not set in the environment");
  }

  const jwksUrl = getWorkOS().userManagement.getJwksUrl(clientId);
  cachedJwks = createRemoteJWKSet(new URL(jwksUrl));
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
