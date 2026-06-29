import { authenticateRequest } from "@/lib/auth/access-token";
import { resolveOpenAiBaseUrl } from "@/lib/hostcontrol";

export const runtime = "edge";

type OpenAIModel = {
  id: string;
  object?: string;
  owned_by?: string;
  created?: number;
};

type ModelsResponse = {
  data?: OpenAIModel[];
};

type LiteLLMModelInfo = {
  friendly_name?: string;
  display_name?: string;
  name?: string;
  supports_reasoning?: boolean;
  reasoning_effort_supported?: boolean;
  reasoning_effort_levels?: string[];
  reasoning_can_disable?: boolean;
  context_length?: number;
  max_input_tokens?: number;
  max_output_tokens?: number;
  input_cost_per_token?: number | null;
  output_cost_per_token?: number | null;
};

type LiteLLMModelInfoRow = {
  model_name?: string;
  model_info?: LiteLLMModelInfo;
};

type ModelInfoResponse = {
  data?: LiteLLMModelInfoRow[];
};

const EFFORT_TIER_ORDER = [
  "minimal",
  "low",
  "medium",
  "high",
  "xhigh",
] as const;

function normalizeEffortLevels(levels: string[] | undefined): string[] {
  if (!Array.isArray(levels)) return [];
  const allowed = new Set<string>(EFFORT_TIER_ORDER);
  const seen = new Set<string>();
  for (const level of levels) {
    if (typeof level === "string" && allowed.has(level)) {
      seen.add(level);
    }
  }
  return EFFORT_TIER_ORDER.filter((tier) => seen.has(tier));
}

function stripTrailingSlash(value: string) {
  return value.replace(/\/+$/, "");
}

function getProxyRoot(baseURL: string) {
  return stripTrailingSlash(baseURL).replace(/\/v1$/, "");
}

export async function GET(req: Request) {
  const auth = await authenticateRequest(req);
  if (!auth.ok) {
    return auth.response;
  }

  const apiKey = process.env.OPENAI_API_KEY;

  if (!apiKey) {
    return Response.json(
      { error: "OPENAI_API_KEY is not set." },
      { status: 500 },
    );
  }

  let baseURL: string;
  try {
    baseURL = await resolveOpenAiBaseUrl();
  } catch (err) {
    return Response.json(
      {
        error: `Could not resolve the completions API from HostControl: ${
          err instanceof Error ? err.message : String(err)
        }`,
      },
      { status: 503 },
    );
  }

  const cleanBaseURL = stripTrailingSlash(baseURL);
  const modelsEndpoint = `${cleanBaseURL}/models`;
  const modelInfoEndpoint = `${getProxyRoot(baseURL)}/model/info`;

  let modelsUpstream: Response;
  try {
    modelsUpstream = await fetch(modelsEndpoint, {
      headers: {
        authorization: `Bearer ${apiKey}`,
        "content-type": "application/json",
      },
      cache: "no-store",
    });
  } catch (err) {
    return Response.json(
      {
        error: `Failed to reach models endpoint at ${modelsEndpoint}: ${
          err instanceof Error ? err.message : String(err)
        }`,
      },
      { status: 502 },
    );
  }

  if (!modelsUpstream.ok) {
    const detail = await modelsUpstream.text().catch(() => "");
    return Response.json(
      {
        error: `Models endpoint returned ${modelsUpstream.status} ${modelsUpstream.statusText}.`,
        detail: detail.slice(0, 500),
      },
      { status: 502 },
    );
  }

  let infoByModel = new Map<string, LiteLLMModelInfo>();

  try {
    const infoUpstream = await fetch(modelInfoEndpoint, {
      headers: {
        authorization: `Bearer ${apiKey}`,
        "content-type": "application/json",
      },
      cache: "no-store",
    });

    if (infoUpstream.ok) {
      const infoPayload = (await infoUpstream.json()) as ModelInfoResponse;

      infoByModel = new Map(
        (infoPayload.data ?? [])
          .filter((row) => typeof row.model_name === "string")
          .map((row) => [row.model_name!, row.model_info ?? {}]),
      );
    }
  } catch {
    infoByModel = new Map();
  }

  const payload = (await modelsUpstream.json()) as ModelsResponse;

  const models = (payload.data ?? [])
    .map((m) => {
      const info = infoByModel.get(m.id) ?? {};
      const friendlyName =
        info.friendly_name ?? info.display_name ?? info.name ?? m.id;

      const supportsReasoning = info.supports_reasoning === true;
      const reasoningEffortLevels = supportsReasoning
        ? normalizeEffortLevels(info.reasoning_effort_levels)
        : [];
      const reasoningCanDisable =
        supportsReasoning && info.reasoning_can_disable === true;

      return {
        id: m.id,
        ownedBy: m.owned_by,
        created: m.created,
        friendlyName,
        displayName: info.display_name,
        name: info.name,
        supportsReasoning,
        reasoningEffortLevels,
        reasoningCanDisable,
        contextLength: info.context_length ?? info.max_input_tokens,
        maxOutputTokens: info.max_output_tokens,
        inputCostPerMillion:
          typeof info.input_cost_per_token === "number"
            ? info.input_cost_per_token * 1_000_000
            : null,
        outputCostPerMillion:
          typeof info.output_cost_per_token === "number"
            ? info.output_cost_per_token * 1_000_000
            : null,
      };
    })
    .filter((m) => typeof m.id === "string" && m.id.length > 0)
    .sort((a, b) => a.friendlyName.localeCompare(b.friendlyName));

  const defaultModel = process.env.OPENAI_CHAT_MODEL ?? models[0]?.id ?? null;

  return Response.json({ models, defaultModel });
}
