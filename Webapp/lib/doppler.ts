import DopplerSDK from "@dopplerhq/node-sdk";

const DOPPLER_TOKEN = process.env.DOPPLER_TOKEN;

let cachedSecrets: Record<string, string> | null = null;
let cacheExpiresAt = 0;

const CACHE_TTL_MS = 5 * 60 * 1000;

function getDopplerClient(): DopplerSDK | null {
  if (!DOPPLER_TOKEN) {
    return null;
  }
  return new DopplerSDK({ accessToken: DOPPLER_TOKEN });
}

export async function getSecrets(): Promise<Record<string, string>> {
  if (cachedSecrets && Date.now() < cacheExpiresAt) {
    return cachedSecrets;
  }

  const client = getDopplerClient();
  if (!client) {
    return {};
  }

  const project = process.env.DOPPLER_PROJECT;
  const config = process.env.DOPPLER_CONFIG;

  if (!project || !config) {
    return {};
  }

  try {
    const response = await client.secrets.list(project, config);
    const secrets: Record<string, string> = {};

    if (response?.secrets) {
      for (const [key, value] of Object.entries(response.secrets)) {
        if (
          value &&
          typeof value === "object" &&
          "computed" in value &&
          typeof value.computed === "string"
        ) {
          secrets[key] = value.computed;
        }
      }
    }

    cachedSecrets = secrets;
    cacheExpiresAt = Date.now() + CACHE_TTL_MS;

    return secrets;
  } catch (err) {
    console.error(
      "[doppler] Failed to fetch secrets:",
      err instanceof Error ? err.message : err
    );
    if (cachedSecrets) {
      return cachedSecrets;
    }
    return {};
  }
}

export async function getSecret(key: string): Promise<string | undefined> {
  if (!key) return undefined;

  const localValue = process.env[key];
  if (localValue && localValue !== "" && !localValue.startsWith("dp.")) {
    return localValue;
  }

  const secrets = await getSecrets();
  return secrets[key] ?? localValue ?? undefined;
}

export function isDopplerConfigured(): boolean {
  return !!(
    process.env.DOPPLER_TOKEN &&
    process.env.DOPPLER_PROJECT &&
    process.env.DOPPLER_CONFIG
  );
}
