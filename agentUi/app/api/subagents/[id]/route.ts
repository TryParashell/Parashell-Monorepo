import { authenticateRequest } from "@/lib/auth/access-token";
import {
  getSubagent,
  killSubagent,
  updateSubagent,
} from "@/lib/subagents/store.server";
import {
  SUBAGENT_STATUSES,
  type SubagentPatch,
  type SubagentStatus,
} from "@/lib/subagents/types";

export const runtime = "nodejs";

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
  const subagent = await getSubagent(auth.userId, id);
  if (!subagent) {
    return Response.json({ error: "Subagent not found." }, { status: 404 });
  }
  return Response.json({ subagent });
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

  const patch: SubagentPatch = {
    ...(typeof body.status === "string" &&
    SUBAGENT_STATUSES.includes(body.status as SubagentStatus)
      ? { status: body.status as SubagentStatus }
      : {}),
    ...(typeof body.summary === "string" || body.summary === null
      ? { summary: body.summary as string | null }
      : {}),
    ...(typeof body.error === "string" || body.error === null
      ? { error: body.error as string | null }
      : {}),
    ...(typeof body.label === "string" && body.label.trim().length > 0
      ? { label: body.label.trim() }
      : {}),
  };

  const subagent = await updateSubagent(auth.userId, id, patch);
  if (!subagent) {
    return Response.json({ error: "Subagent not found." }, { status: 404 });
  }
  return Response.json({ subagent });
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
  const { root, affected } = await killSubagent(auth.userId, id);
  if (!root) {
    return Response.json({ error: "Subagent not found." }, { status: 404 });
  }
  return Response.json({ subagent: root, killed: affected });
}
