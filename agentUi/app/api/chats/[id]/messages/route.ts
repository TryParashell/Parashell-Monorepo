import type { ExportedMessageRepository } from "@assistant-ui/react";

import { authenticateRequest } from "@/lib/auth/access-token";
import { getMessages, saveMessages } from "@/lib/chat-store.server";

export const runtime = "nodejs";

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseRepository(value: unknown): ExportedMessageRepository | null {
  if (!isPlainObject(value) || !Array.isArray(value.messages)) {
    return null;
  }
  for (const item of value.messages) {
    if (
      !isPlainObject(item) ||
      !isPlainObject(item.message) ||
      typeof item.message.id !== "string"
    ) {
      return null;
    }
  }
  return value as unknown as ExportedMessageRepository;
}

export async function GET(
  req: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const auth = await authenticateRequest(req);
  if (!auth.ok) {
    return auth.response;
  }

  const { id } = await params;

  try {
    const repository = await getMessages(auth.userId, id);
    if (!repository) {
      return Response.json({ error: "Chat not found." }, { status: 404 });
    }
    return Response.json({ repository });
  } catch (err) {
    return Response.json(
      {
        error: err instanceof Error ? err.message : "Failed to load messages.",
      },
      { status: 500 },
    );
  }
}

export async function PUT(
  req: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const auth = await authenticateRequest(req);
  if (!auth.ok) {
    return auth.response;
  }

  const { id } = await params;

  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return Response.json({ error: "Invalid JSON body." }, { status: 400 });
  }

  const repository = isPlainObject(body)
    ? parseRepository(body.repository)
    : null;
  if (!repository) {
    return Response.json(
      { error: "A valid repository is required." },
      { status: 400 },
    );
  }

  try {
    const saved = await saveMessages(auth.userId, id, repository);
    if (!saved) {
      return Response.json({ error: "Chat not found." }, { status: 404 });
    }
    return new Response(null, { status: 204 });
  } catch (err) {
    return Response.json(
      {
        error: err instanceof Error ? err.message : "Failed to save messages.",
      },
      { status: 500 },
    );
  }
}
