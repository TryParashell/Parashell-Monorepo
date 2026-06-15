import { getDb } from "@/lib/db";
import { authorizationCodes } from "@/lib/schema";
import { eq, and, sql } from "drizzle-orm";
import type { NextRequest } from "next/server";

const encoder = new TextEncoder();

const CODE_VERIFIER_PATTERN = /^[A-Za-z0-9._~-]+$/;

async function computeS256Challenge(codeVerifier: string): Promise<string> {
  const digest = await crypto.subtle.digest(
    "SHA-256",
    encoder.encode(codeVerifier)
  );
  const bytes = new Uint8Array(digest);
  let binary = "";
  for (let i = 0; i < bytes.length; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

export async function POST(request: NextRequest) {
  let body: {
    grant_type?: string;
    code?: string;
    code_verifier?: string;
    redirect_uri?: string;
  };

  const contentType = request.headers.get("content-type") ?? "";

  if (contentType.includes("application/x-www-form-urlencoded")) {
    const formData = await request.formData();
    body = {
      grant_type: formData.get("grant_type") as string | undefined,
      code: formData.get("code") as string | undefined,
      code_verifier: formData.get("code_verifier") as string | undefined,
      redirect_uri: formData.get("redirect_uri") as string | undefined,
    };
  } else {
    try {
      body = await request.json();
    } catch {
      return Response.json(
        {
          error: "invalid_request",
          error_description: "Invalid request body",
        },
        { status: 400 }
      );
    }
  }

  if (body.grant_type !== "authorization_code") {
    return Response.json(
      {
        error: "unsupported_grant_type",
        error_description: "grant_type must be authorization_code",
      },
      { status: 400 }
    );
  }

  if (!body.code || typeof body.code !== "string") {
    return Response.json(
      { error: "invalid_request", error_description: "code is required" },
      { status: 400 }
    );
  }

  if (body.code.length > 256) {
    return Response.json(
      {
        error: "invalid_request",
        error_description: "code is too long",
      },
      { status: 400 }
    );
  }

  if (!body.code_verifier || typeof body.code_verifier !== "string") {
    return Response.json(
      {
        error: "invalid_request",
        error_description: "code_verifier is required",
      },
      { status: 400 }
    );
  }

  if (body.code_verifier.length < 43 || body.code_verifier.length > 128) {
    return Response.json(
      {
        error: "invalid_request",
        error_description:
          "code_verifier must be between 43 and 128 characters per RFC 7636",
      },
      { status: 400 }
    );
  }

  if (!CODE_VERIFIER_PATTERN.test(body.code_verifier)) {
    return Response.json(
      {
        error: "invalid_request",
        error_description:
          "code_verifier contains invalid characters",
      },
      { status: 400 }
    );
  }

  if (!body.redirect_uri || typeof body.redirect_uri !== "string") {
    return Response.json(
      {
        error: "invalid_request",
        error_description: "redirect_uri is required",
      },
      { status: 400 }
    );
  }

  if (body.redirect_uri.length > 2048) {
    return Response.json(
      {
        error: "invalid_request",
        error_description: "redirect_uri is too long",
      },
      { status: 400 }
    );
  }

  const db = await getDb();

  const claimed = await db
    .update(authorizationCodes)
    .set({ used: true })
    .where(
      and(
        eq(authorizationCodes.code, body.code),
        eq(authorizationCodes.used, false),
        sql`${authorizationCodes.expiresAt} > now()`
      )
    )
    .returning();

  const authCode = claimed[0];

  if (!authCode) {
    const expired = await db
      .select({ id: authorizationCodes.id })
      .from(authorizationCodes)
      .where(
        and(
          eq(authorizationCodes.code, body.code),
          sql`${authorizationCodes.expiresAt} <= now()`
        )
      )
      .limit(1);

    if (expired.length > 0) {
      return Response.json(
        {
          error: "invalid_grant",
          error_description: "Authorization code has expired",
        },
        { status: 400 }
      );
    }

    return Response.json(
      {
        error: "invalid_grant",
        error_description:
          "Invalid or already used authorization code",
      },
      { status: 400 }
    );
  }

  if (authCode.redirectUri !== body.redirect_uri) {
    return Response.json(
      {
        error: "invalid_grant",
        error_description: "redirect_uri does not match",
      },
      { status: 400 }
    );
  }

  const computedChallenge = await computeS256Challenge(body.code_verifier);

  if (computedChallenge !== authCode.codeChallenge) {
    return Response.json(
      {
        error: "invalid_grant",
        error_description:
          "code_verifier does not match code_challenge",
      },
      { status: 400 }
    );
  }

  const accessToken = authCode.accessToken;

  return Response.json({
    access_token: accessToken,
    token_type: "Bearer",
    scope: "openid profile email",
    expires_in: 3600,
  });
}
