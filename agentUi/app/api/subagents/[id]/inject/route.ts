import { authenticateRequest } from "@/lib/auth/access-token";
import { addInjectedMessage } from "@/lib/subagents/store.server";

export const runtime = "nodejs";

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export async function POST(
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

  const content =
    typeof body.content === "string" && body.content.trim().length > 0
      ? body.content.trim()
      : null;
  if (!content) {
    return Response.json({ error: "content is required." }, { status: 400 });
  }

  const injected = await addInjectedMessage(auth.userId, id, content);
  if (!injected) {
    return Response.json(
      {
        error:
          "Cannot inject context: the subagent was not found or has already finished.",
      },
      { status: 409 },
    );
  }
  return Response.json({ injected });
}
