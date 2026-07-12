import "server-only";

import { resolveOpenAiBaseUrl } from "@/lib/hostcontrol";

const CACHE_TTL_MS = 60_000;

type PriceEntry = {
  inputCostPerToken: number | null;
  outputCostPerToken: number | null;
};

type ModelInfo = {
  input_cost_per_token?: number | null;
  output_cost_per_token?: number | null;
};

type ModelInfoRow = {
  model_name?: string;
  model_info?: ModelInfo;
};

type ModelInfoResponse = {
  data?: ModelInfoRow[];
};

export type CompletionUsageTokens = {
  inputTokens?: number;
  outputTokens?: number;
};

let cache: { map: Map<string, PriceEntry>; expires: number } | null = null;
let inflight: Promise<Map<string, PriceEntry>> | null = null;

function stripTrailingSlash(value: string): string {
  return value.replace(/\/+$/, "");
}

function getProxyRoot(baseURL: string): string {
  return stripTrailingSlash(baseURL).replace(/\/v1$/, "");
}

function toPrice(value: number | null | undefined): number | null {
  return typeof value === "number" && Number.isFinite(value) && value >= 0
    ? value
    : null;
}

async function fetchPriceMap(token: string): Promise<Map<string, PriceEntry>> {
  const baseURL = await resolveOpenAiBaseUrl();
  const endpoint = `${getProxyRoot(baseURL)}/model/info`;
  const response = await fetch(endpoint, {
    headers: {
      authorization: `Bearer ${token}`,
      "content-type": "application/json",
    },
    cache: "no-store",
  });
  if (!response.ok) {
    return new Map();
  }
  const payload = (await response.json()) as ModelInfoResponse;
  const map = new Map<string, PriceEntry>();
  for (const row of payload.data ?? []) {
    if (typeof row.model_name !== "string" || row.model_name.length === 0) {
      continue;
    }
    const info = row.model_info ?? {};
    map.set(row.model_name, {
      inputCostPerToken: toPrice(info.input_cost_per_token),
      outputCostPerToken: toPrice(info.output_cost_per_token),
    });
  }
  return map;
}

async function getPriceMap(token: string): Promise<Map<string, PriceEntry>> {
  const now = Date.now();
  if (cache && cache.expires > now) {
    return cache.map;
  }
  if (inflight) {
    return inflight;
  }
  inflight = (async () => {
    try {
      const map = await fetchPriceMap(token);
      if (map.size > 0) {
        cache = { map, expires: Date.now() + CACHE_TTL_MS };
      }
      return map;
    } finally {
      inflight = null;
    }
  })();
  return inflight;
}

function normalizeModelId(id: string): string {
  return id.startsWith("openrouter/") ? id.slice("openrouter/".length) : id;
}

function findEntry(
  map: Map<string, PriceEntry>,
  modelId: string,
): PriceEntry | undefined {
  const direct = map.get(modelId);
  if (direct) {
    return direct;
  }
  const normalized = normalizeModelId(modelId);
  for (const [name, entry] of map) {
    if (normalizeModelId(name) === normalized) {
      return entry;
    }
  }
  return undefined;
}

export async function computeCompletionCostUsd(
  token: string,
  modelId: string | null,
  usage: CompletionUsageTokens | undefined,
): Promise<number | null> {
  if (!modelId || !usage) {
    return null;
  }
  const inputTokens =
    typeof usage.inputTokens === "number" && Number.isFinite(usage.inputTokens)
      ? usage.inputTokens
      : 0;
  const outputTokens =
    typeof usage.outputTokens === "number" &&
    Number.isFinite(usage.outputTokens)
      ? usage.outputTokens
      : 0;
  if (inputTokens <= 0 && outputTokens <= 0) {
    return null;
  }
  const map = await getPriceMap(token);
  const entry = findEntry(map, modelId);
  if (
    !entry ||
    entry.inputCostPerToken === null ||
    entry.outputCostPerToken === null
  ) {
    return null;
  }
  const cost =
    inputTokens * entry.inputCostPerToken +
    outputTokens * entry.outputCostPerToken;
  return Number.isFinite(cost) && cost > 0 ? cost : null;
}
