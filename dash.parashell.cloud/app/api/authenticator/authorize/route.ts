import { withAuth } from "@workos-inc/authkit-nextjs";
import { getDb } from "@/lib/db";
import { authorizationCodes } from "@/lib/schema";
import type { NextRequest } from "next/server";

const BASE64URL_PATTERN = /^[A-Za-z0-9_-]+$/;

function isValidBase64Url(value: string): boolean {
  return BASE64URL_PATTERN.test(value);
}

export async function POST(request: NextRequest) {
  const session = await withAuth({ ensureSignedIn: true });

  if (!session.accessToken) {
    return Response.json(
      { error: "server_error", error_description: "No access token in session" },
      { status: 500 }
    );
  }

  let body: {
    redirect_uri?: string;
    code_challenge?: string;
    code_challenge_method?: string;
    state?: string;
  };

  try {
    body = await request.json();
  } catch {
    return Response.json(
      { error: "invalid_request", error_description: "Invalid JSON body" },
      { status: 400 }
    );
  }

  const redirectUri = body.redirect_uri;
  const codeChallenge = body.code_challenge;
  const codeChallengeMethod = body.code_challenge_method;
  const state = body.state;

  if (!redirectUri || typeof redirectUri !== "string") {
    return Response.json(
      { error: "invalid_request", error_description: "redirect_uri is required" },
      { status: 400 }
    );
  }

  if (redirectUri.length > 2048) {
    return Response.json(
      { error: "invalid_request", error_description: "redirect_uri is too long" },
      { status: 400 }
    );
  }

  let parsedUri: URL;
  try {
    parsedUri = new URL(redirectUri);
  } catch {
    return Response.json(
      { error: "invalid_request", error_description: "redirect_uri must be a valid URL" },
      { status: 400 }
    );
  }

  if (parsedUri.protocol !== "https:" && parsedUri.protocol !== "http:") {
    return Response.json(
      { error: "invalid_request", error_description: "redirect_uri must use http or https" },
      { status: 400 }
    );
  }

  if (!codeChallenge || typeof codeChallenge !== "string") {
    return Response.json(
      { error: "invalid_request", error_description: "code_challenge is required" },
      { status: 400 }
    );
  }

  if (codeChallenge.length < 43 || codeChallenge.length > 128) {
    return Response.json(
      { error: "invalid_request", error_description: "code_challenge must be between 43 and 128 characters" },
      { status: 400 }
    );
  }

  if (!isValidBase64Url(codeChallenge)) {
    return Response.json(
      { error: "invalid_request", error_description: "code_challenge must be a valid base64url string" },
      { status: 400 }
    );
  }

  if (codeChallengeMethod !== "S256") {
    return Response.json(
      { error: "invalid_request", error_description: "code_challenge_method must be S256" },
      { status: 400 }
    );
  }

  if (state !== undefined && state !== null) {
    if (typeof state !== "string" || state.length > 1024) {
      return Response.json(
        { error: "invalid_request", error_description: "state must be a string of 1024 characters or fewer" },
        { status: 400 }
      );
    }
  }

  const codeBytes = new Uint8Array(48);
  crypto.getRandomValues(codeBytes);
  let code = "";
  for (let i = 0; i < codeBytes.length; i++) {
    code += codeBytes[i].toString(16).padStart(2, "0");
  }

  const id = crypto.randomUUID();
  const expiresAt = new Date(Date.now() + 10 * 60 * 1000);

  const db = await getDb();
  await db.insert(authorizationCodes).values({
    id,
    code,
    workosId: session.user.id,
    accessToken: session.accessToken,
    codeChallenge,
    codeChallengeMethod,
    redirectUri,
    used: false,
    expiresAt,
  });

  const redirectTarget = new URL(redirectUri);
  redirectTarget.searchParams.set("code", code);
  if (state) {
    redirectTarget.searchParams.set("state", state);
  }

  return Response.json({ redirect_uri: redirectTarget.toString() });
}
