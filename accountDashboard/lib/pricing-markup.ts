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

const MARKUP_SCALE = 1000;

/**
 * Integer (micro-USD) billing split used by the ledger path. Mirrors
 * {@link computeBilledUsd} but keeps everything in integers so there is no
 * float drift on the money path, and returns the credit/overage breakdown the
 * ledger records separately. `balanceMicros` is the authoritative ledger
 * balance; usage up to it bills at the credit markup, the remainder (when
 * overages are enabled) bills at the overage markup.
 */
export function computeBilledMicros(params: {
  rawMicros: bigint;
  balanceMicros: bigint;
  creditMarkup: number;
  overageMarkup: number;
  overagesEnabled: boolean;
}): { billedMicros: bigint; creditPortionMicros: bigint; overagePortionMicros: bigint } {
  const { rawMicros, overagesEnabled } = params;
  if (rawMicros <= 0n) {
    return { billedMicros: 0n, creditPortionMicros: 0n, overagePortionMicros: 0n };
  }

  const creditMarkup = BigInt(Math.round(params.creditMarkup * MARKUP_SCALE));
  const overageMarkup = BigInt(Math.round(params.overageMarkup * MARKUP_SCALE));
  const balance = params.balanceMicros > 0n ? params.balanceMicros : 0n;

  const normalBilled = (rawMicros * creditMarkup) / BigInt(MARKUP_SCALE);

  if (normalBilled <= balance) {
    return {
      billedMicros: normalBilled,
      creditPortionMicros: normalBilled,
      overagePortionMicros: 0n,
    };
  }

  if (!overagesEnabled) {
    return {
      billedMicros: balance,
      creditPortionMicros: balance,
      overagePortionMicros: 0n,
    };
  }

  const rawCoveredByCredit = (balance * BigInt(MARKUP_SCALE)) / creditMarkup;
  const rawOverage =
    rawMicros > rawCoveredByCredit ? rawMicros - rawCoveredByCredit : 0n;
  const overagePortion = (rawOverage * overageMarkup) / BigInt(MARKUP_SCALE);

  return {
    billedMicros: balance + overagePortion,
    creditPortionMicros: balance,
    overagePortionMicros: overagePortion,
  };
}
