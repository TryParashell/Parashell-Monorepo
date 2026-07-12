# Account Dashboard

## Local Testing

```powershell
pnpm dev
```

For local runs that need secrets, start the app through Doppler:

```powershell
doppler run -- pnpm dev
```

## Vercel Deployment

Account Dashboard deploys as its own Vercel project through
`.github/workflows/deploy-accountdashboard.yml`. The workflow runs on pushes to
`main` that touch `accountDashboard/**`, and can also be started manually with
`workflow_dispatch`.

## GitHub Actions Secrets

Doppler should sync these values to GitHub Actions repository secrets:

- `DASH_CD_VERCEL_TOKEN`
- `DASH_CD_VERCEL_ORG_ID`
- `DASH_CD_VERCEL_PROJECT_ID`

These are CD-only secrets for the GitHub Actions workflow. Application runtime
variables belong on the Account Dashboard Vercel project instead.

## Vercel Runtime Variables

Configure these on the Account Dashboard Vercel project Production environment:

- `APP_URL`
- `DATABASE_URL`
- `WORKOS_CLIENT_ID`
- `WORKOS_API_KEY`
- `WORKOS_COOKIE_PASSWORD`
- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`
- `STRIPE_FREE_PRICE_ID`
- `STRIPE_PRO_PRICE_ID`
- `STRIPE_POWER_PRICE_ID`
- `STRIPE_ULTRA_PRICE_ID`
- `STRIPE_OVERAGE_PRICE_ID`
- `INTERNAL_BILLING_SECRET`
- `UPSTASH_REDIS_REST_URL`
- `UPSTASH_REDIS_REST_TOKEN`
- `HCAPTCHA_SECRET`

Optional:

- `NEXT_PUBLIC_WORKOS_REDIRECT_URI`
- `STRIPE_OVERAGE_METER_EVENT_NAME`
- `STRIPE_CREDIT_MARKUP` (default `1.25`)
- `STRIPE_OVERAGE_MARKUP` (default `1.5`)
- `STRIPE_METER_UNITS_PER_USD` (default `1000000`)
- `BILLING_LEDGER_ENABLED` (default off)
- `BILLING_RECONCILIATION_TOLERANCE_USD` (default `0.01`)

## Credit Ledger

The authoritative credit balance lives in an append-only `credit_ledger` table
in this app's Postgres, not in Stripe. Every credit-affecting action is a signed
entry in integer micro-USD (`1_000_000` micros = `$1`): `grant` (monthly plan
allotment), `debit` (in-plan usage), `overage_debit` (beyond-allotment usage,
which drives Stripe metering only), `expire` (cycle end — rollover is off),
`adjustment`, and `refund`. Balance is the signed sum of every non-`overage_debit`
entry, so it never goes negative and gives true real-time gating. Debits are
atomic (`FOR UPDATE` + a unique `idempotency_key`), so concurrent requests can't
overspend and a late/duplicate usage report is a safe no-op. On such a replay the
debit reports `applied: false`, and `/usage` skips re-metering the overage to
Stripe (whose `identifier` dedup is only a rolling window), so a duplicate can
never double-bill invoiced overage — the ledger is the durable idempotency
boundary. On a paid-invoice renewal (`invoice.paid` /
`subscription_cycle`), the previous cycle's leftover balance is expired
(rollover is off) and the new allotment granted in a **single transaction**, so
a concurrent debit sees either the old balance or the fully-renewed balance —
never a zero-balance gap that would misprice in-cycle usage as overage or
hard-block a non-overage plan.

`BILLING_LEDGER_ENABLED` dark-launches this path. When off (the default),
`getCreditBalance`, `/authorize`, and `/usage` use the legacy Stripe
credit-grant balance. When on, the ledger is the source of truth and only the
overage portion of usage is metered to Stripe.

Exhaustion behavior is per tier: free (`Hobby`) is a hard block at zero
(`402`); paid tiers hard-block unless the user has overages enabled, in which
case beyond-allotment usage is allowed and metered to Stripe.

### Cutover

1. Migrate the schema (`credit_ledger`): `doppler run -- pnpm db:migrate`.
2. With `BILLING_LEDGER_ENABLED` **unset** (so `getCreditBalance` still reads
   Stripe), dry-run then commit the backfill of existing balances:
   `doppler run -- pnpm billing:backfill` then
   `doppler run -- pnpm billing:backfill --commit`.
3. Set `BILLING_LEDGER_ENABLED=true`.
4. Periodically call `POST /api/internal/billing/reconcile` per customer
   (internal secret required) to compare ledger overage against Stripe metered
   usage; drift beyond the tolerance is logged as an error.
- `BILLING_RESERVATION_TTL_SECONDS` (default `60`)

`UPSTASH_REDIS_REST_URL` / `UPSTASH_REDIS_REST_TOKEN` back a per-customer usage
reservation used by `/api/internal/billing/usage`. An atomic Lua script tracks
billed usage reported in the last `BILLING_RESERVATION_TTL_SECONDS` and subtracts
it from the live Stripe balance, so concurrent completions for the same customer
cannot both draw against the same credits and over-report metered usage while
Stripe's meter aggregation catches up. Redis is a transient coordination layer
only — Stripe remains the billing source of truth. When Upstash is not
configured the endpoint falls back to a point-in-time balance (no concurrency
guarantee).

`STRIPE_OVERAGE_PRICE_ID` must reference a **recurring, usage-based (metered)**
monthly price backed by a Stripe Billing Meter — not a one-off price, with sum
aggregation. Usage is reported as an integer count of meter units, where
`STRIPE_METER_UNITS_PER_USD` units equal one US dollar of billed cost. At the
default (`1000000`, i.e. micro-dollars) set the price to
`unit_amount_decimal: "0.0001"` (cents per unit) so metered cost tracks billed
cost one-to-one and monetary credit grants draw down exactly. If you change
`STRIPE_METER_UNITS_PER_USD` to `N`, set the price to `unit_amount_decimal`
`= 100 / N` cents. Reporting sub-cent usage at this granularity avoids the
rounding loss a whole-cent unit would incur for cheap models. The markups are
applied in code to the reported value, so the unit price is independent of
markup. `STRIPE_OVERAGE_METER_EVENT_NAME` overrides the meter event name; when
unset it is resolved from the price's attached meter.

`STRIPE_CREDIT_MARKUP` marks up usage drawn against the included monthly credit
grant (a `$20` plan buys `$20 / 1.25 = $16` of raw model cost). Once the grant
is exhausted, further usage bills at `STRIPE_OVERAGE_MARKUP`. Usage that
straddles the boundary is split so each portion bills at its correct rate. Both
must be `>= 1`; the displayed credit balance stays equal to the plan price.

`INTERNAL_BILLING_SECRET` is a shared secret the backend LiteLLM proxy sends as
the `X-Internal-Billing-Secret` header to `/api/internal/billing/authorize` and
`/api/internal/billing/usage`. It must match the value configured on the
backend `API` service.

If `NEXT_PUBLIC_WORKOS_REDIRECT_URI` is not set, the app derives it from
`APP_URL` as `<APP_URL>/callback`.

## First Production Setup

1. Create the Vercel project with `accountDashboard` as the root directory. If
   the project is connected to GitHub, disable Vercel's automatic Git
   deployments so GitHub Actions remains the deploy path.
2. Add the runtime variables above to the Vercel Production environment.
3. Add the `DASH_CD_*` secrets to GitHub Actions repository secrets.
4. From `accountDashboard`, run the database migration against the production
   database:

   ```powershell
   doppler run -- pnpm db:migrate
   ```

5. In WorkOS, add `<APP_URL>/callback` to the dashboard application's allowed
   redirect URIs.
6. In Stripe, add a production webhook endpoint at
   `<APP_URL>/api/stripe/webhook` and use its signing secret as
   `STRIPE_WEBHOOK_SECRET`.
