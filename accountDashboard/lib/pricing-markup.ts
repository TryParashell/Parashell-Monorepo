const DEFAULT_CREDIT_MARKUP = 1.25;
const DEFAULT_OVERAGE_MARKUP = 1.5;

function readMarkup(name: string, fallback: number): number {
  const raw = process.env[name];
  if (raw === undefined || raw.trim().length === 0) {
    return fallback;
  }
  const parsed = Number(raw);
  if (!Number.isFinite(parsed) || parsed < 1) {
    return fallback;
  }
  return parsed;
}

export function getCreditMarkup(): number {
  return readMarkup("STRIPE_CREDIT_MARKUP", DEFAULT_CREDIT_MARKUP);
}

export function getOverageMarkup(): number {
  return readMarkup("STRIPE_OVERAGE_MARKUP", DEFAULT_OVERAGE_MARKUP);
}

export function computeBilledUsd(params: {
  rawUsd: number;
  balanceUsd: number;
  creditMarkup: number;
  overageMarkup: number;
  overagesEnabled: boolean;
}): number {
  const { rawUsd, balanceUsd, creditMarkup, overageMarkup, overagesEnabled } =
    params;

  if (!Number.isFinite(rawUsd) || rawUsd <= 0) {
    return 0;
  }

  const remainingCredit = Math.max(balanceUsd, 0);
  const normalBilled = rawUsd * creditMarkup;

  if (normalBilled <= remainingCredit) {
    return normalBilled;
  }

  if (!overagesEnabled) {
    return remainingCredit;
  }

  const rawCoveredByCredit = remainingCredit / creditMarkup;
  const rawOverage = rawUsd - rawCoveredByCredit;
  return remainingCredit + rawOverage * overageMarkup;
}
