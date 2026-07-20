import { authenticateRequest } from "@/lib/auth/access-token";
import { captureError } from "@/lib/observability";
import { deleteChat, updateChat } from "@/lib/chat-store.server";
import type { ChatSessionPatch } from "@/lib/chat-types";

export const runtime = "nodejs";

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export async function PATCH(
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

  if (!isPlainObject(body)) {
    return Response.json({ error: "Body must be an object." }, { status: 400 });
  }

  const patch: ChatSessionPatch = {
    ...(typeof body.name === "string" && body.name.trim().length > 0
      ? { name: body.name.trim() }
      : {}),
    ...(typeof body.icon === "string" && body.icon.trim().length > 0
      ? { icon: body.icon.trim() }
      : {}),
    ...(typeof body.starred === "boolean" ? { starred: body.starred } : {}),
    ...(typeof body.archived === "boolean" ? { archived: body.archived } : {}),
  };

  try {
    const chat = await updateChat(auth.userId, id, patch);
    if (!chat) {
      return Response.json({ error: "Chat not found." }, { status: 404 });
    }
    return Response.json({ chat });
  } catch (err) {
    captureError(err, { route: "chats/[id]", op: "update", chatId: id });
    return Response.json(
      { error: err instanceof Error ? err.message : "Failed to update chat." },
      { status: 500 },
    );
  }
}

export async function DELETE(
  req: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const auth = await authenticateRequest(req);
  if (!auth.ok) {
    return auth.response;
  }

  const { id } = await params;

  try {
    await deleteChat(auth.userId, id);
    return new Response(null, { status: 204 });
  } catch (err) {
    captureError(err, { route: "chats/[id]", op: "delete", chatId: id });
    return Response.json(
      { error: err instanceof Error ? err.message : "Failed to delete chat." },
      { status: 500 },
    );
  }
}
