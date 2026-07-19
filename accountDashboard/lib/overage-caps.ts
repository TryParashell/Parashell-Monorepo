import { microsToUsd, usdToMicros } from "@/lib/ledger";
import { getSystemOverageCapUsd, OVERAGE_SOFT_CAP_THRESHOLDS } from "@/lib/plans";

export type EffectiveOverageCap = {
  systemCapUsd: number;
  userLimitUsd: number | null;
  effectiveCapUsd: number;
  effectiveCapMicros: bigint;
};

export function resolveEffectiveOverageCap(params: {
  planSlug: string;
  userLimitMicros: bigint | null;
}): EffectiveOverageCap {
  const systemCapUsd = getSystemOverageCapUsd(params.planSlug);
  const userLimitUsd =
    params.userLimitMicros !== null
      ? microsToUsd(params.userLimitMicros)
      : null;

  const effectiveCapUsd =
    userLimitUsd !== null
      ? Math.min(systemCapUsd, userLimitUsd)
      : systemCapUsd;

  return {
    systemCapUsd,
    userLimitUsd,
    effectiveCapUsd,
    effectiveCapMicros: usdToMicros(effectiveCapUsd),
  };
}

export function highestThresholdCrossed(params: {
  usedUsd: number;
  capUsd: number;
}): number | null {
  const { usedUsd, capUsd } = params;
  if (capUsd <= 0 || usedUsd <= 0) {
    return null;
  }
  const ratio = usedUsd / capUsd;
  let crossed: number | null = null;
  for (const threshold of OVERAGE_SOFT_CAP_THRESHOLDS) {
    if (ratio >= threshold) {
      crossed = threshold;
    }
  }
  return crossed;
}

export function thresholdsToInvoice(params: {
  usedUsd: number;
  capUsd: number;
  alreadyInvoicedThresholds: number[];
}): number[] {
  const { usedUsd, capUsd, alreadyInvoicedThresholds } = params;
  if (capUsd <= 0 || usedUsd <= 0) {
    return [];
  }
  const ratio = usedUsd / capUsd;
  const done = new Set(alreadyInvoicedThresholds);
  return OVERAGE_SOFT_CAP_THRESHOLDS.filter(
    (threshold) => ratio >= threshold && !done.has(threshold),
  );
}
