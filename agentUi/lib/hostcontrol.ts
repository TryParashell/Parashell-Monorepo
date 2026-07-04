const DEFAULT_HOSTCONTROL_URL = "https://hostcontrol.parashell.cloud/a.json";
const HOSTCONTROL_SCHEMA = 1;
const CACHE_TTL_MS = 60_000;
const USER_AGENT = "PS-AgentUI/0.1.2";
const DEVICE_ID = "agentui-next";
const DEVICE_ID_HEADER = "X-Parashell-D-ID";

export const EPHEMERAL_SERVICE_ID = "eph";
export const API_SERVICE_ID = "api";
export const WOS_SERVICE_ID = "wos";

const LOOPBACK_HOSTNAMES = new Set(["localhost"]);

type HostControlService = {
  host?: unknown;
  extra_data?: unknown;
};

type HostControlDocument = {
  schema?: unknown;
  services?: Record<string, HostControlService> | unknown;
};

export type ResolvedService = {
  url: string;
  extra: Record<string, unknown>;
};

function hostnameOf(host: string): string {
  const withScheme = host.includes("://") ? host : `//${host}`;
  try {
    return new URL(withScheme).hostname.toLowerCase();
  } catch {
    return "";
  }
}

function isLoopbackHost(host: string): boolean {
  const name = hostnameOf(host);
  if (!name) {
    return false;
  }
  if (LOOPBACK_HOSTNAMES.has(name)) {
    return true;
  }
  if (name === "::1" || name === "[::1]") {
    return true;
  }
  return /^127\.\d{1,3}\.\d{1,3}\.\d{1,3}$/.test(name);
}

function serviceUrl(host: string): string {
  const trimmed = host.trim();
  if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
    return trimmed.replace(/\/+$/, "");
  }
  const scheme = isLoopbackHost(trimmed) ? "http://" : "https://";
  return scheme + trimmed.replace(/\/+$/, "");
}

const cache = new Map<string, { service: ResolvedService; expires: number }>();
const inflight = new Map<string, Promise<ResolvedService>>();

async function fetchService(serviceId: string): Promise<ResolvedService> {
  const documentUrl =
    process.env.HOSTCONTROL_URL?.trim() || DEFAULT_HOSTCONTROL_URL;

  const response = await fetch(documentUrl, {
    headers: {
      accept: "application/json",
      "user-agent": USER_AGENT,
      [DEVICE_ID_HEADER]: DEVICE_ID,
    },
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`HostControl returned status ${response.status}`);
  }

  const document = (await response.json()) as HostControlDocument;
  if (!document || document.schema !== HOSTCONTROL_SCHEMA) {
    throw new Error("Unexpected HostControl schema");
  }

  const services = document.services;
  const service =
    typeof services === "object" && services !== null
      ? (services as Record<string, HostControlService>)[serviceId]
      : undefined;
  const host = service?.host;
  if (typeof host !== "string" || host.length === 0) {
    throw new Error(`HostControl has no host for service "${serviceId}"`);
  }

  const extra =
    service &&
    typeof service.extra_data === "object" &&
    service.extra_data !== null
      ? (service.extra_data as Record<string, unknown>)
      : {};

  return { url: serviceUrl(host), extra };
}

export async function resolveService(
  serviceId: string,
): Promise<ResolvedService> {
  const now = Date.now();
  const cached = cache.get(serviceId);
  if (cached && cached.expires > now) {
    return cached.service;
  }

  const existing = inflight.get(serviceId);
  if (existing) {
    return existing;
  }

  const pending = (async () => {
    try {
      const service = await fetchService(serviceId);
      cache.set(serviceId, { service, expires: Date.now() + CACHE_TTL_MS });
      return service;
    } finally {
      inflight.delete(serviceId);
    }
  })();

  inflight.set(serviceId, pending);
  return pending;
}

export async function resolveServiceUrl(serviceId: string): Promise<string> {
  return (await resolveService(serviceId)).url;
}

export function resolveEphemeralUrl(): Promise<string> {
  return resolveServiceUrl(EPHEMERAL_SERVICE_ID);
}

export async function resolveOpenAiBaseUrl(): Promise<string> {
  const service = await resolveService(API_SERVICE_ID);
  const rawSchema = service.extra.schema;
  const schema =
    typeof rawSchema === "string"
      ? rawSchema.trim().replace(/^\/+|\/+$/g, "")
      : "";
  return schema ? `${service.url}/${schema}` : service.url;
}
