import { RESUMABLE_STREAM_ID_HEADER } from "assistant-stream/resumable";

import { authenticateRequest } from "@/lib/auth/access-token";
import {
  getResumableStreamContext,
  streamIdBelongsToUser,
} from "@/lib/resumable-stream";

export const runtime = "nodejs";
export const maxDuration = 300;

function noContent(): Response {
  return new Response(null, {
    status: 204,
    headers: { "cache-control": "no-store" },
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
    return noContent();
  }

  const resumableContext = await getResumableStreamContext();
  const stream = await resumableContext.resume(streamId);
  if (!stream) {
    return noContent();
  }

  const headers = new Headers({
    "content-type": "text/event-stream",
    "cache-control": "no-cache, no-transform",
    connection: "keep-alive",
    [RESUMABLE_STREAM_ID_HEADER]: streamId,
  });

  return new Response(stream, { headers });
}
