import { getRedis } from "@/lib/redis";
import { computeBilledUsd } from "@/lib/pricing-markup";

const MICROS_PER_USD = 1_000_000;
const MARKUP_SCALE = 1000;
const DEFAULT_RESERVATION_TTL_SECONDS = 60;

const RESERVE_AND_BILL_LUA = `
local seen = redis.call('GET', KEYS[2])
if seen then
  return tonumber(seen)
end

local reserved = tonumber(redis.call('GET', KEYS[1]) or '0')
local balance = tonumber(ARGV[1])
local raw = tonumber(ARGV[2])
local creditMarkup = tonumber(ARGV[3])
local overageMarkup = tonumber(ARGV[4])
local overagesEnabled = tonumber(ARGV[5])
local ttl = tonumber(ARGV[6])

local billed = 0
if raw > 0 then
  local available = balance - reserved
  if available < 0 then
    available = 0
  end

  local normal = math.floor(raw * creditMarkup / 1000)
  if normal <= available then
    billed = normal
  elseif overagesEnabled == 0 then
    billed = available
  else
    local rawCovered = math.floor(available * 1000 / creditMarkup)
    local rawOverage = raw - rawCovered
    if rawOverage < 0 then
      rawOverage = 0
    end
    billed = available + math.floor(rawOverage * overageMarkup / 1000)
  end

  if billed < 0 then
    billed = 0
  end
end

redis.call('INCRBY', KEYS[1], billed)
redis.call('EXPIRE', KEYS[1], ttl)
redis.call('SET', KEYS[2], billed, 'EX', ttl)
return billed
`;

const RELEASE_RESERVATION_LUA = `
local seen = redis.call('GET', KEYS[2])
if not seen then
  return 0
end
local billed = tonumber(seen)
local remaining = redis.call('DECRBY', KEYS[1], billed)
if remaining < 0 then
  redis.call('SET', KEYS[1], 0)
end
redis.call('DEL', KEYS[2])
return billed
`;

function reservationTtlSeconds(): number {
  const raw = process.env.BILLING_RESERVATION_TTL_SECONDS;
  if (raw === undefined || raw.trim().length === 0) {
    return DEFAULT_RESERVATION_TTL_SECONDS;
  }
  const parsed = Number(raw);
  if (!Number.isFinite(parsed) || parsed < 1) {
    return DEFAULT_RESERVATION_TTL_SECONDS;
  }
  return Math.floor(parsed);
}

function reservedKey(stripeCustomerId: string): string {
  return `billing:reserved:${stripeCustomerId}`;
}

function seenKey(stripeCustomerId: string, idempotencyKey: string): string {
  return `billing:reserved:seen:${stripeCustomerId}:${idempotencyKey}`;
}

export type ReserveAndBillParams = {
  stripeCustomerId: string;
  rawUsd: number;
  balanceUsd: number;
  creditMarkup: number;
  overageMarkup: number;
  overagesEnabled: boolean;
  idempotencyKey: string;
};

export async function reserveAndBill(
  params: ReserveAndBillParams,
): Promise<number> {
  const redis = getRedis();

  if (!redis) {
    return computeBilledUsd({
      rawUsd: params.rawUsd,
      balanceUsd: params.balanceUsd,
      creditMarkup: params.creditMarkup,
      overageMarkup: params.overageMarkup,
      overagesEnabled: params.overagesEnabled,
    });
  }

  const balanceMicros = Math.max(
    0,
    Math.round(params.balanceUsd * MICROS_PER_USD),
  );
  const rawMicros = Math.max(0, Math.round(params.rawUsd * MICROS_PER_USD));
  const creditMarkup = Math.round(params.creditMarkup * MARKUP_SCALE);
  const overageMarkup = Math.round(params.overageMarkup * MARKUP_SCALE);

  const billedMicros = (await redis.eval(
    RESERVE_AND_BILL_LUA,
    [
      reservedKey(params.stripeCustomerId),
      seenKey(params.stripeCustomerId, params.idempotencyKey),
    ],
    [
      balanceMicros,
      rawMicros,
      creditMarkup,
      overageMarkup,
      params.overagesEnabled ? 1 : 0,
      reservationTtlSeconds(),
    ],
  )) as number;

  return Number(billedMicros) / MICROS_PER_USD;
}

export async function releaseReservation(params: {
  stripeCustomerId: string;
  idempotencyKey: string;
}): Promise<void> {
  const redis = getRedis();
  if (!redis) {
    return;
  }

  try {
    await redis.eval(
      RELEASE_RESERVATION_LUA,
      [
        reservedKey(params.stripeCustomerId),
        seenKey(params.stripeCustomerId, params.idempotencyKey),
      ],
      [],
    );
  } catch (err) {
    console.error(
      `[usage-reservation] Failed to release reservation for ${params.stripeCustomerId}:`,
      err instanceof Error ? err.message : err,
    );
  }
}
