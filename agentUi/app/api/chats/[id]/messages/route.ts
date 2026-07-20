import { authenticateRequest } from "@/lib/auth/access-token";
import { captureError } from "@/lib/observability";
import {
  getMessages,
  updateUiMessageClientTiming,
} from "@/lib/chat-store.server";

export const runtime = "nodejs";

const MAX_CLIENT_TOTAL_MS = 3_600_000;

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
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
    return Response.json(repository);
  } catch (err) {
    captureError(err, { route: "chats/[id]/messages", op: "get", chatId: id });
    return Response.json(
      {
        error: err instanceof Error ? err.message : "Failed to load messages.",
      },
      { status: 500 },
    );
  }
}

export async function PATCH(
  req: Request,
  { params }: { params: Promise<{ id: string }> },
) {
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

  const messageId = body.messageId;
  const timingId = body.timingId;
  const clientTotalMs = body.clientTotalMs;
  if (
    typeof messageId !== "string" ||
    messageId.length === 0 ||
    messageId.length > 256 ||
    typeof timingId !== "string" ||
    timingId.length === 0 ||
    timingId.length > 256 ||
    typeof clientTotalMs !== "number" ||
    !Number.isFinite(clientTotalMs) ||
    clientTotalMs < 0 ||
    clientTotalMs > MAX_CLIENT_TOTAL_MS
  ) {
    return Response.json(
      { error: "Invalid message timing payload." },
      { status: 400 },
    );
  }

  const { id } = await params;
  try {
    const updated = await updateUiMessageClientTiming(
      auth.userId,
      id,
      messageId,
      timingId,
      clientTotalMs,
    );
    if (!updated) {
      return Response.json({ error: "Message not found." }, { status: 404 });
    }
    return new Response(null, { status: 204 });
  } catch (err) {
    captureError(err, {
      route: "chats/[id]/messages",
      op: "update-timing",
      chatId: id,
    });
    return Response.json(
      {
        error:
          err instanceof Error ? err.message : "Failed to save message timing.",
      },
      { status: 500 },
    );
  }
}
