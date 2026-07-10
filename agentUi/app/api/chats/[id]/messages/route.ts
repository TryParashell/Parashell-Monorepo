import { authenticateRequest } from "@/lib/auth/access-token";
import { getMessages } from "@/lib/chat-store.server";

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

  try {
    const repository = await getMessages(auth.userId, id);
    if (!repository) {
      return Response.json({ error: "Chat not found." }, { status: 404 });
    }
    return Response.json(repository);
  } catch (err) {
    return Response.json(
      {
        error: err instanceof Error ? err.message : "Failed to load messages.",
      },
      { status: 500 },
    );
  }
}
