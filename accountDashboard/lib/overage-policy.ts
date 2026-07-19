import type { Plan } from "@/lib/plans";

const SOFT_INVOICE_RATIO = 0.75;

const HARD_CAP_USD: Record<Plan["slug"], number> = {
  free: 0,
  pro: 50,
  power: 150,
  ultra: 500,
};

export function getHardOverageCapUsd(planSlug: string): number {
  return HARD_CAP_USD[planSlug as Plan["slug"]] ?? 0;
}

export function getEffectiveOverageLimitUsd(
  planSlug: string,
  configuredLimitUsd: number | null,
): number {
  const hardCapUsd = getHardOverageCapUsd(planSlug);
  if (configuredLimitUsd === null) {
    return hardCapUsd;
  }
  return Math.min(Math.max(configuredLimitUsd, 0), hardCapUsd);
}

export function getSoftInvoiceThresholdUsd(
  planSlug: string,
  configuredLimitUsd: number | null,
): number {
  return (
    getEffectiveOverageLimitUsd(planSlug, configuredLimitUsd) *
    SOFT_INVOICE_RATIO
  );
}

export function getSoftInvoiceThresholdUnits(
  planSlug: string,
  configuredLimitUsd: number | null,
  unitsPerUsd: number,
): number {
  if (!Number.isFinite(unitsPerUsd) || unitsPerUsd < 1) {
    return 0;
  }
  return Math.round(
    getSoftInvoiceThresholdUsd(planSlug, configuredLimitUsd) * unitsPerUsd,
  );
}
