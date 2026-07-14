import { authenticateRequest } from "@/lib/auth/access-token";
import { getSubagentTranscript } from "@/lib/subagents/store.server";

export const runtime = "nodejs";

export async function GET(
  req: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const auth = await authenticateRequest(req);
  if (!auth.ok) {
    return auth.response;
  }

  const { id } = await params;
  const transcript = await getSubagentTranscript(auth.userId, id);
  if (!transcript) {
    return Response.json({ error: "Subagent not found." }, { status: 404 });
  }
  return Response.json(transcript);
}
