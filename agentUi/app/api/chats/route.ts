import { authenticateRequest } from "@/lib/auth/access-token";
import { captureError } from "@/lib/observability";
import { listChats, upsertChat } from "@/lib/chat-store.server";
import type { ChatSessionInput } from "@/lib/chat-types";

export const runtime = "nodejs";

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function asNonEmptyString(value: unknown): string | null {
  return typeof value === "string" && value.trim().length > 0
    ? value.trim()
    : null;
}

export async function GET(req: Request) {
  const auth = await authenticateRequest(req);
  if (!auth.ok) {
    return auth.response;
  }

  try {
    const chats = await listChats(auth.userId);
    return Response.json({ chats });
  } catch (err) {
    captureError(err, { route: "chats", op: "list" });
    return Response.json(
      { error: err instanceof Error ? err.message : "Failed to load chats." },
      { status: 500 },
    );
  }
}

export async function POST(req: Request) {
  const auth = await authenticateRequest(req);
  if (!auth.ok) {
    return auth.response;
  }

  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return Response.json({ error: "Invalid JSON body." }, { status: 400 });
  }

  if (!isPlainObject(body)) {
    return Response.json({ error: "Body must be an object." }, { status: 400 });
  }

  const id = asNonEmptyString(body.id);
  const name = asNonEmptyString(body.name);
  const icon = asNonEmptyString(body.icon);
  if (!id || !name || !icon) {
    return Response.json(
      { error: "id, name, and icon are required." },
      { status: 400 },
    );
  }

  const input: ChatSessionInput = {
    id,
    name,
    icon,
    ...(typeof body.starred === "boolean" ? { starred: body.starred } : {}),
    ...(typeof body.archived === "boolean" ? { archived: body.archived } : {}),
  };

  try {
    const chat = await upsertChat(auth.userId, input);
    return Response.json({ chat });
  } catch (err) {
    captureError(err, { route: "chats", op: "upsert", chatId: id });
    return Response.json(
      { error: err instanceof Error ? err.message : "Failed to save chat." },
      { status: 409 },
    );
  }
}
