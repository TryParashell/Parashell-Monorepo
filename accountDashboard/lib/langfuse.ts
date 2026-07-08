export type UsageModelBreakdown = {
  model: string;
  inputTokens: number;
  outputTokens: number;
  totalTokens: number;
  traces: number;
  observations: number;
  cost: number;
};

export type UsageDay = {
  date: string;
  inputTokens: number;
  outputTokens: number;
  totalTokens: number;
  traces: number;
  observations: number;
  cost: number;
  models: UsageModelBreakdown[];
};

export type UsageTotals = {
  inputTokens: number;
  outputTokens: number;
  totalTokens: number;
  traces: number;
  observations: number;
  cost: number;
};

export type UserUsage = {
  userId: string;
  from: string;
  to: string;
  currency: "usd";
  totals: UsageTotals;
  daily: UsageDay[];
};

export class LangfuseConfigError extends Error {}

export class LangfuseRequestError extends Error {
  readonly status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

type LangfuseDailyModelUsage = {
  model: string | null;
  inputUsage: number | null;
  outputUsage: number | null;
  totalUsage: number | null;
  countTraces: number | null;
  countObservations: number | null;
  totalCost: number | null;
};

type LangfuseDailyEntry = {
  date: string;
  countTraces: number | null;
  countObservations: number | null;
  totalCost: number | null;
  usage: LangfuseDailyModelUsage[] | null;
};

type LangfuseDailyResponse = {
  data: LangfuseDailyEntry[];
  meta: {
    page: number;
    limit: number;
    totalItems: number;
    totalPages: number;
  };
};

const DEFAULT_HOST = "https://us.cloud.langfuse.com";
const PAGE_LIMIT = 100;
const MAX_PAGES = 200;

function requiredEnv(name: string): string {
  const value = process.env[name]?.trim();
  if (!value) {
    throw new LangfuseConfigError(`${name} is not set in the environment`);
  }
  return value;
}

function resolveHost(): string {
  const host = process.env.LANGFUSE_HOST?.trim() || DEFAULT_HOST;
  return host.replace(/\/+$/, "");
}

function basicAuthHeader(publicKey: string, secretKey: string): string {
  const encoded = btoa(`${publicKey}:${secretKey}`);
  return `Basic ${encoded}`;
}

function toFiniteNumber(value: number | null | undefined): number {
  return typeof value === "number" && Number.isFinite(value) ? value : 0;
}

function emptyTotals(): UsageTotals {
  return {
    inputTokens: 0,
    outputTokens: 0,
    totalTokens: 0,
    traces: 0,
    observations: 0,
    cost: 0,
  };
}

function normalizeDay(entry: LangfuseDailyEntry): UsageDay {
  const models: UsageModelBreakdown[] = (entry.usage ?? []).map((usage) => {
    const inputTokens = toFiniteNumber(usage.inputUsage);
    const outputTokens = toFiniteNumber(usage.outputUsage);
    const totalTokens =
      toFiniteNumber(usage.totalUsage) || inputTokens + outputTokens;
    return {
      model: usage.model ?? "unknown",
      inputTokens,
      outputTokens,
      totalTokens,
      traces: toFiniteNumber(usage.countTraces),
      observations: toFiniteNumber(usage.countObservations),
      cost: toFiniteNumber(usage.totalCost),
    };
  });

  const inputTokens = models.reduce((acc, model) => acc + model.inputTokens, 0);
  const outputTokens = models.reduce(
    (acc, model) => acc + model.outputTokens,
    0,
  );

  return {
    date: entry.date,
    inputTokens,
    outputTokens,
    totalTokens: models.reduce((acc, model) => acc + model.totalTokens, 0),
    traces: toFiniteNumber(entry.countTraces),
    observations: toFiniteNumber(entry.countObservations),
    cost: toFiniteNumber(entry.totalCost),
    models,
  };
}

async function fetchDailyPage(
  host: string,
  authorization: string,
  userId: string,
  fromTimestamp: string,
  toTimestamp: string,
  page: number,
): Promise<LangfuseDailyResponse> {
  const url = new URL(`${host}/api/public/metrics/daily`);
  url.searchParams.set("userId", userId);
  url.searchParams.set("fromTimestamp", fromTimestamp);
  url.searchParams.set("toTimestamp", toTimestamp);
  url.searchParams.set("limit", String(PAGE_LIMIT));
  url.searchParams.set("page", String(page));

  const response = await fetch(url, {
    headers: {
      Authorization: authorization,
      Accept: "application/json",
    },
    cache: "no-store",
  });

  if (!response.ok) {
    throw new LangfuseRequestError(
      `Langfuse responded with status ${response.status}`,
      response.status,
    );
  }

  return (await response.json()) as LangfuseDailyResponse;
}

export async function fetchUserUsage(
  userId: string,
  fromTimestamp: string,
  toTimestamp: string,
): Promise<UserUsage> {
  const publicKey = requiredEnv("LANGFUSE_PUBLIC_KEY");
  const secretKey = requiredEnv("LANGFUSE_SECRET_KEY");
  const host = resolveHost();
  const authorization = basicAuthHeader(publicKey, secretKey);

  const daily: UsageDay[] = [];
  let page = 1;
  let totalPages = 1;

  do {
    const body = await fetchDailyPage(
      host,
      authorization,
      userId,
      fromTimestamp,
      toTimestamp,
      page,
    );
    totalPages = Math.max(1, body.meta?.totalPages ?? 1);
    for (const entry of body.data ?? []) {
      daily.push(normalizeDay(entry));
    }
    page += 1;
  } while (page <= totalPages && page <= MAX_PAGES);

  daily.sort((a, b) => a.date.localeCompare(b.date));

  const totals = daily.reduce((acc, day) => {
    acc.inputTokens += day.inputTokens;
    acc.outputTokens += day.outputTokens;
    acc.totalTokens += day.totalTokens;
    acc.traces += day.traces;
    acc.observations += day.observations;
    acc.cost += day.cost;
    return acc;
  }, emptyTotals());

  return {
    userId,
    from: fromTimestamp,
    to: toTimestamp,
    currency: "usd",
    totals,
    daily,
  };
}
