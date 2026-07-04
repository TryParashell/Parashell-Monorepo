import { createRemoteJWKSet, jwtVerify, type JWTPayload } from "jose";

import { resolveService, WOS_SERVICE_ID } from "@/lib/hostcontrol";

type JwkSet = ReturnType<typeof createRemoteJWKSet>;

type WorkosAuthConfig = {
  clientId: string;
  jwksUrl: string;
  issuer?: string;
  audience?: string;
};

let cachedConfig: Promise<WorkosAuthConfig> | null = null;
let cachedJwks: { url: string; jwks: JwkSet } | null = null;

function asString(value: unknown): string {
  return typeof value === "string" ? value.trim() : "";
}

function envValue(name: string): string {
  return process.env[name]?.trim() ?? "";
}

function jwksUrlForClient(clientId: string): string {
  return `https://api.workos.com/sso/jwks/${clientId}`;
}

function getJwks(jwksUrl: string): JwkSet {
  if (cachedJwks?.url === jwksUrl) {
    return cachedJwks.jwks;
  }

  const jwks = createRemoteJWKSet(new URL(jwksUrl));
  cachedJwks = { url: jwksUrl, jwks };
  return jwks;
}

async function resolveWorkosAuthConfig(): Promise<WorkosAuthConfig> {
  const envClientId = envValue("WORKOS_CLIENT_ID");
  if (envClientId) {
    return {
      clientId: envClientId,
      jwksUrl: envValue("WORKOS_JWKS_URL") || jwksUrlForClient(envClientId),
      issuer: envValue("WORKOS_JWT_ISSUER") || undefined,
      audience: envValue("WORKOS_JWT_AUDIENCE") || undefined,
    };
  }

  const service = await resolveService(WOS_SERVICE_ID);
  const clientId = asString(service.extra.client_id);
  if (!clientId) {
    throw new Error("HostControl WOS service is missing client_id");
  }

  return {
    clientId,
    jwksUrl: envValue("WORKOS_JWKS_URL") || jwksUrlForClient(clientId),
    issuer: envValue("WORKOS_JWT_ISSUER") || undefined,
    audience: envValue("WORKOS_JWT_AUDIENCE") || undefined,
  };
}

function getWorkosAuthConfig(): Promise<WorkosAuthConfig> {
  if (!cachedConfig) {
    cachedConfig = resolveWorkosAuthConfig().catch((err) => {
      cachedConfig = null;
      throw err;
    });
  }
  return cachedConfig;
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
    const config = await getWorkosAuthConfig();
    const { payload } = await jwtVerify(token, getJwks(config.jwksUrl), {
      ...(config.issuer ? { issuer: config.issuer } : {}),
      ...(config.audience ? { audience: config.audience } : {}),
    });
    if (payload.client_id !== config.clientId) {
      return null;
    }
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
