export type PlanSlug = "free" | "pro" | "power" | "ultra";

export interface PlanDefinition {
  slug: PlanSlug;
  name: string;
  includedCredits: number;
  stripePriceId: string;
}

export interface WebhookConfig {
  stripeSecretKey: string;
  stripeWebhookSecret: string;
  databaseUrl: string;
  overagePriceId: string | null;
  signatureToleranceSeconds: number;
  gcpProjectId: string;
  firestoreDatabaseId: string;
  idempotencyCollection: string;
  idempotencyTtlSeconds: number;
  plans: PlanDefinition[];
}

const DEFAULT_SIGNATURE_TOLERANCE_SECONDS = 300;
const DEFAULT_IDEMPOTENCY_TTL_SECONDS = 30 * 24 * 60 * 60;
const DEFAULT_FIRESTORE_DATABASE_ID = "(default)";
const DEFAULT_IDEMPOTENCY_COLLECTION = "stripe_webhook_events";

function requireEnv(name: string): string {
  const value = process.env[name];
  if (typeof value !== "string" || value.trim().length === 0) {
    throw new Error(`Missing required environment variable: ${name}`);
  }
  return value.trim();
}

function optionalEnv(name: string): string | null {
  const value = process.env[name];
  if (typeof value !== "string" || value.trim().length === 0) {
    return null;
  }
  return value.trim();
}

function parseToleranceSeconds(): number {
  const raw = optionalEnv("STRIPE_SIGNATURE_TOLERANCE_SECONDS");
  if (raw === null) {
    return DEFAULT_SIGNATURE_TOLERANCE_SECONDS;
  }

  const parsed = Number.parseInt(raw, 10);
  if (!Number.isFinite(parsed) || parsed <= 0 || parsed > 3600) {
    throw new Error(
      "STRIPE_SIGNATURE_TOLERANCE_SECONDS must be a positive integer no greater than 3600"
    );
  }
  return parsed;
}

function parseIdempotencyTtlSeconds(): number {
  const raw = optionalEnv("IDEMPOTENCY_TTL_SECONDS");
  if (raw === null) {
    return DEFAULT_IDEMPOTENCY_TTL_SECONDS;
  }

  const parsed = Number.parseInt(raw, 10);
  if (!Number.isFinite(parsed) || parsed < 3600) {
    throw new Error(
      "IDEMPOTENCY_TTL_SECONDS must be an integer of at least 3600 (one hour)"
    );
  }
  return parsed;
}

function resolveGcpProjectId(): string {
  const explicit =
    optionalEnv("GCP_PROJECT_ID") ??
    optionalEnv("GOOGLE_CLOUD_PROJECT") ??
    optionalEnv("GCLOUD_PROJECT");
  if (explicit === null) {
    throw new Error(
      "Missing required environment variable: GCP_PROJECT_ID (or GOOGLE_CLOUD_PROJECT)"
    );
  }
  return explicit;
}

function buildPlans(): PlanDefinition[] {
  const definitions: Array<{
    slug: PlanSlug;
    name: string;
    includedCredits: number;
    priceEnv: string;
  }> = [
    { slug: "free", name: "Hobby", includedCredits: 5, priceEnv: "STRIPE_FREE_PRICE_ID" },
    { slug: "pro", name: "Pro", includedCredits: 20, priceEnv: "STRIPE_PRO_PRICE_ID" },
    { slug: "power", name: "Power", includedCredits: 50, priceEnv: "STRIPE_POWER_PRICE_ID" },
    { slug: "ultra", name: "Ultra", includedCredits: 200, priceEnv: "STRIPE_ULTRA_PRICE_ID" },
  ];

  const plans: PlanDefinition[] = [];
  for (const def of definitions) {
    const stripePriceId = optionalEnv(def.priceEnv);
    if (stripePriceId === null) {
      continue;
    }
    plans.push({
      slug: def.slug,
      name: def.name,
      includedCredits: def.includedCredits,
      stripePriceId,
    });
  }

  if (plans.length === 0) {
    throw new Error(
      "No plan price IDs configured. Set at least one of STRIPE_FREE_PRICE_ID, STRIPE_PRO_PRICE_ID, STRIPE_POWER_PRICE_ID, STRIPE_ULTRA_PRICE_ID"
    );
  }

  return plans;
}

let cachedConfig: WebhookConfig | null = null;

export function loadConfig(): WebhookConfig {
  if (cachedConfig !== null) {
    return cachedConfig;
  }

  cachedConfig = {
    stripeSecretKey: requireEnv("STRIPE_SECRET_KEY"),
    stripeWebhookSecret: requireEnv("STRIPE_WEBHOOK_SECRET"),
    databaseUrl: requireEnv("DATABASE_URL"),
    overagePriceId: optionalEnv("STRIPE_OVERAGE_PRICE_ID"),
    signatureToleranceSeconds: parseToleranceSeconds(),
    gcpProjectId: resolveGcpProjectId(),
    firestoreDatabaseId:
      optionalEnv("FIRESTORE_DATABASE_ID") ?? DEFAULT_FIRESTORE_DATABASE_ID,
    idempotencyCollection:
      optionalEnv("IDEMPOTENCY_COLLECTION") ?? DEFAULT_IDEMPOTENCY_COLLECTION,
    idempotencyTtlSeconds: parseIdempotencyTtlSeconds(),
    plans: buildPlans(),
  };

  return cachedConfig;
}

export function resetConfigCache(): void {
  cachedConfig = null;
}
