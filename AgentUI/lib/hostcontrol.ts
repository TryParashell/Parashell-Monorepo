const DEFAULT_HOSTCONTROL_URL = "https://hostcontrol.parashell.cloud/a.json";
const HOSTCONTROL_SCHEMA = 1;
const CACHE_TTL_MS = 60_000;
const USER_AGENT = "PS-AgentUI/0.1.2";
const DEVICE_ID = "agentui-next";
const DEVICE_ID_HEADER = "X-Parashell-D-ID";

export const EPHEMERAL_SERVICE_ID = "eph";

const LOOPBACK_HOSTNAMES = new Set(["localhost"]);

type HostControlService = {
  host?: unknown;
};

type HostControlDocument = {
  schema?: unknown;
  services?: Record<string, HostControlService> | unknown;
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

const cache = new Map<string, { url: string; expires: number }>();
const inflight = new Map<string, Promise<string>>();

async function fetchServiceUrl(serviceId: string): Promise<string> {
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

  return serviceUrl(host);
}

export async function resolveServiceUrl(serviceId: string): Promise<string> {
  const now = Date.now();
  const cached = cache.get(serviceId);
  if (cached && cached.expires > now) {
    return cached.url;
  }

  const existing = inflight.get(serviceId);
  if (existing) {
    return existing;
  }

  const pending = (async () => {
    try {
      const url = await fetchServiceUrl(serviceId);
      cache.set(serviceId, { url, expires: Date.now() + CACHE_TTL_MS });
      return url;
    } finally {
      inflight.delete(serviceId);
    }
  })();

  inflight.set(serviceId, pending);
  return pending;
}

export function resolveEphemeralUrl(): Promise<string> {
  return resolveServiceUrl(EPHEMERAL_SERVICE_ID);
}
