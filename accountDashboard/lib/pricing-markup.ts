const DEFAULT_CREDIT_MARKUP = 1.25;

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

export function computeBilledUsd(params: {
  rawUsd: number;
  balanceUsd: number;
  creditMarkup: number;
}): number {
  const { rawUsd, balanceUsd, creditMarkup } = params;

  if (!Number.isFinite(rawUsd) || rawUsd <= 0) {
    return 0;
  }

  const remainingCredit = Math.max(balanceUsd, 0);
  const normalBilled = rawUsd * creditMarkup;

  return normalBilled <= remainingCredit ? normalBilled : remainingCredit;
}

const MARKUP_SCALE = 1000;

export function computeBilledMicros(params: {
  rawMicros: bigint;
  balanceMicros: bigint;
  creditMarkup: number;
}): {
  billedMicros: bigint;
  creditPortionMicros: bigint;
} {
  const { rawMicros } = params;
  if (rawMicros <= 0n) {
    return {
      billedMicros: 0n,
      creditPortionMicros: 0n,
    };
  }

  const creditMarkup = BigInt(Math.round(params.creditMarkup * MARKUP_SCALE));
  const balance = params.balanceMicros > 0n ? params.balanceMicros : 0n;

  const normalBilled = (rawMicros * creditMarkup) / BigInt(MARKUP_SCALE);

  if (normalBilled <= balance) {
    return {
      billedMicros: normalBilled,
      creditPortionMicros: normalBilled,
    };
  }

  return {
    billedMicros: balance,
    creditPortionMicros: balance,
  };
}
