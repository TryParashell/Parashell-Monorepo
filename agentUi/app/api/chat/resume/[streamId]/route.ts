import { RESUMABLE_STREAM_ID_HEADER } from "assistant-stream/resumable";

import { authenticateRequest } from "@/lib/auth/access-token";
import {
  getResumableStreamContext,
  streamIdBelongsToUser,
} from "@/lib/resumable-stream";

export const runtime = "nodejs";
export const maxDuration = 300;

function jsonError(message: string, status: number): Response {
  return new Response(JSON.stringify({ error: message }), {
    status,
    headers: { "content-type": "application/json" },
  });
}

export async function GET(
  req: Request,
  context: { params: Promise<{ streamId: string }> },
): Promise<Response> {
  const auth = await authenticateRequest(req);
  if (!auth.ok) {
    return auth.response;
  }

  const { streamId } = await context.params;
  if (!streamId || !streamIdBelongsToUser(streamId, auth.userId)) {
    return jsonError("You do not have access to this stream.", 403);
  }

  const resumableContext = await getResumableStreamContext();
  const stream = await resumableContext.resume(streamId);
  if (!stream) {
    return new Response(null, {
      status: 204,
      headers: { "cache-control": "no-store" },
    });
  }

  const headers = new Headers({
    "content-type": "text/event-stream",
    "cache-control": "no-cache, no-transform",
    connection: "keep-alive",
    [RESUMABLE_STREAM_ID_HEADER]: streamId,
  });

  return new Response(stream, { headers });
}
