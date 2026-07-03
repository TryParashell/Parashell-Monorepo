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

  cachedJwks = createRemoteJWKSet(
    new URL(`https://api.workos.com/sso/jwks/${clientId}`),
  );
  return cachedJwks;
}

function expectedIssuer(): string | undefined {
  const explicit = process.env.WORKOS_JWT_ISSUER?.trim();
  return explicit && explicit.length > 0 ? explicit : undefined;
}

function expectedAudience(): string | undefined {
  const audience = process.env.WORKOS_JWT_AUDIENCE?.trim();
  return audience && audience.length > 0 ? audience : undefined;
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
  try {
    const issuer = expectedIssuer();
    const audience = expectedAudience();
    const { payload } = await jwtVerify(token, getJwks(), {
      ...(issuer ? { issuer } : {}),
      ...(audience ? { audience } : {}),
    });
    return payload;
  } catch {
    return null;
  }
}

export type AuthenticatedRequest =
  | { ok: true; userId: string; token: string; claims: JWTPayload }
  | { ok: false; response: Response };

function unauthorized(message: string, invalidToken: boolean): Response {
  const challenge = invalidToken
    ? 'Bearer realm="parashell", error="invalid_token"'
    : 'Bearer realm="parashell"';
  return new Response(JSON.stringify({ error: message }), {
    status: 401,
    headers: {
      "content-type": "application/json",
      "WWW-Authenticate": challenge,
    },
  });
}

export async function authenticateRequest(
  req: Request,
): Promise<AuthenticatedRequest> {
  const token = extractBearerToken(req.headers.get("authorization"));
  if (!token) {
    return {
      ok: false,
      response: unauthorized("Authentication required.", false),
    };
  }

  const claims = await verifyWorkosAccessToken(token);
  if (!claims || typeof claims.sub !== "string" || claims.sub.length === 0) {
    return {
      ok: false,
      response: unauthorized("The session is invalid or has expired.", true),
    };
  }

  return { ok: true, userId: claims.sub, token, claims };
}
