import { getRedis } from "@/lib/redis";
import { computeBilledUsd } from "@/lib/pricing-markup";

const MICROS_PER_USD = 1_000_000;
const MARKUP_SCALE = 1000;
const DEFAULT_RESERVATION_TTL_SECONDS = 60;

const RESERVE_AND_BILL_LUA = `
local reserved = tonumber(redis.call('GET', KEYS[1]) or '0')
local balance = tonumber(ARGV[1])
local raw = tonumber(ARGV[2])
local creditMarkup = tonumber(ARGV[3])
local overageMarkup = tonumber(ARGV[4])
local overagesEnabled = tonumber(ARGV[5])
local ttl = tonumber(ARGV[6])

if raw <= 0 then
  return 0
end

local available = balance - reserved
if available < 0 then
  available = 0
end

local normal = math.floor(raw * creditMarkup / 1000)
local billed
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

redis.call('INCRBY', KEYS[1], billed)
redis.call('EXPIRE', KEYS[1], ttl)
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

export type ReserveAndBillParams = {
  stripeCustomerId: string;
  rawUsd: number;
  balanceUsd: number;
  creditMarkup: number;
  overageMarkup: number;
  overagesEnabled: boolean;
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
  if (rawMicros <= 0) {
    return 0;
  }

  const creditMarkup = Math.round(params.creditMarkup * MARKUP_SCALE);
  const overageMarkup = Math.round(params.overageMarkup * MARKUP_SCALE);
  const key = `billing:reserved:${params.stripeCustomerId}`;

  const billedMicros = (await redis.eval(
    RESERVE_AND_BILL_LUA,
    [key],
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
