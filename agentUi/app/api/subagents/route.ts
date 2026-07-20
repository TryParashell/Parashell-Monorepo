import { authenticateRequest } from "@/lib/auth/access-token";
import { captureError } from "@/lib/observability";
import { listSubagents, spawnSubagent } from "@/lib/subagents/store.server";
import {
  MAX_SUBAGENT_DEPTH,
  type SubagentSpawnInput,
} from "@/lib/subagents/types";
import type { ReasoningEffortChoice } from "@/lib/model-store";

export const runtime = "nodejs";

const VALID_EFFORTS: ReasoningEffortChoice[] = [
  "off",
  "minimal",
  "low",
  "medium",
  "high",
  "xhigh",
  "max",
];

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

  const chatId = new URL(req.url).searchParams.get("chatId");
  if (!chatId) {
    return Response.json(
      { error: "A chatId query parameter is required." },
      { status: 400 },
    );
  }

  try {
    const subagents = await listSubagents(auth.userId, chatId);
    return Response.json({ subagents });
  } catch (err) {
    captureError(err, { route: "subagents", op: "list", chatId });
    return Response.json(
      {
        error: err instanceof Error ? err.message : "Failed to load subagents.",
      },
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
  const chatId = asNonEmptyString(body.chatId);
  const label = asNonEmptyString(body.label);
  const systemPrompt = asNonEmptyString(body.systemPrompt);
  const userPrompt = asNonEmptyString(body.userPrompt);
  const modelId = asNonEmptyString(body.modelId);
  const depth = typeof body.depth === "number" ? body.depth : NaN;
  const reasoningEffort =
    typeof body.reasoningEffort === "string" &&
    VALID_EFFORTS.includes(body.reasoningEffort as ReasoningEffortChoice)
      ? (body.reasoningEffort as ReasoningEffortChoice)
      : "medium";
  const parentSubagentId = asNonEmptyString(body.parentSubagentId);

  if (!id || !chatId || !label || !systemPrompt || !userPrompt || !modelId) {
    return Response.json(
      {
        error:
          "id, chatId, label, systemPrompt, userPrompt, and modelId are required.",
      },
      { status: 400 },
    );
  }

  if (!Number.isInteger(depth) || depth < 1 || depth > MAX_SUBAGENT_DEPTH) {
    return Response.json(
      {
        error: `depth must be an integer between 1 and ${MAX_SUBAGENT_DEPTH}.`,
      },
      { status: 400 },
    );
  }

  const input: SubagentSpawnInput = {
    id,
    chatId,
    parentSubagentId,
    depth,
    label,
    systemPrompt,
    userPrompt,
    modelId,
    reasoningEffort,
  };

  const result = await spawnSubagent(auth.userId, input);
  if (!result.ok) {
    return Response.json({ error: result.error }, { status: 400 });
  }
  return Response.json({ subagent: result.subagent });
}
