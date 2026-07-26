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
- `INTERNAL_BILLING_SECRET`
- `HCAPTCHA_SECRET`

Optional:

- `NEXT_PUBLIC_WORKOS_REDIRECT_URI`
- `STRIPE_CREDIT_MARKUP` (default `1.25`)

## Credit Ledger

The authoritative credit balance lives in an append-only `credit_ledger` table
in this app's Postgres, not in Stripe. Every credit-affecting action is a signed
entry in integer micro-USD (`1_000_000` micros = `$1`): `grant` (monthly plan
allotment), `debit` (usage), `expire` (cycle end — rollover is off),
`adjustment`, and `refund`. Balance is the signed sum of every entry, so it
never goes negative and gives true real-time gating. Debits are atomic
(`FOR UPDATE` + a unique `idempotency_key`), so concurrent requests can't
overspend and a late/duplicate usage report is a safe no-op. On such a replay
the debit reports `applied: false`. On a paid-invoice renewal (`invoice.paid` /
`subscription_cycle`), the previous cycle's leftover balance is expired
(rollover is off) and the new allotment granted in a **single transaction**, so
a concurrent debit sees either the old balance or the fully-renewed balance —
never a zero-balance gap that would misprice in-cycle usage or hard-block a plan
mid-cycle.

The ledger is the sole source of truth: `getCreditBalance`, `/authorize`, and
`/usage` all read and write it. Stripe's credit-grant balance is not read at
runtime.

### Buckets: plan credits vs promotional lots

Every entry belongs to a `bucket`. Plan/monthly credits live in the `plan`
bucket. A promotional credit grant created in the Stripe Dashboard is mirrored
(via `billing.credit_grant.created`) into its own lot `promo:<credit_grant_id>`
with the grant's `expires_at`.

- **Promo-first spend.** Debits draw from promotional lots first (soonest-expiry
  first), then the `plan` pool, writing one debit row per bucket touched
  (`allocatePromoFirst`). This keeps use-it-or-lose-it credits from expiring
  unused while paid credits sit idle.
- **Time-based expiry, no cron.** A promo lot stops counting toward the spendable
  balance at its `expires_at`; `computeSpendableMicros` excludes expired lots at
  read time, so no scheduled sweep is needed. Voiding the grant in Stripe
  (`billing.credit_grant.updated` with `voided_at`) writes an `expire` entry that
  zeroes the lot immediately.
- **Cycle isolation.** `renewCycle` (paid renewal) and `expireBalance`
  (`subscription.deleted`) only expire the `plan` bucket, so an unexpired promo
  lot survives a renewal or cancellation and keeps its own one-month clock. This
  also means a demo user with only promotional credits and no subscription can
  spend them until they expire.

The displayed balance is the spendable balance (plan pool plus non-expired promo
lots), so expired promotional credits drop out of the shown total at their
expiry.

Exhaustion behavior is a hard block at zero (`402`) on every tier: once credits
are gone, further usage is refused until the next renewal or an upgrade.

Included credits equal the plan price in dollar-equivalent credits, drawn down
at `STRIPE_CREDIT_MARKUP` (a `$20` plan buys `$20 / 1.25 = $16` of raw model
cost).

Payment state gates service: `past_due` keeps already-paid credits usable while
Stripe retries the failed invoice. Configure Stripe Billing Revenue Recovery to
use Smart Retries and transition exhausted retries to `unpaid`; `unpaid` revokes
all AI token access until the invoice is paid and Stripe returns the
subscription to `active`.

Each Stripe plan credit grant (used for invoicing only) is tagged with a
`priority` so multiple grants burn down in a deterministic order per Stripe's
credit-grant guidance.

### Cutover

1. Migrate the schema (`credit_ledger`): `doppler run -- pnpm db:migrate`.
2. Dry-run then commit the one-time backfill that seeds each customer's ledger
   from their current Stripe credit-grant balance (the script reads Stripe
   directly): `doppler run -- pnpm billing:backfill` then
   `doppler run -- pnpm billing:backfill --commit`. Run this before serving
   traffic on a database that has existing Stripe balances.

`STRIPE_CREDIT_MARKUP` marks up usage drawn against the included monthly credit
grant (a `$20` plan buys `$20 / 1.25 = $16` of raw model cost). It must be
`>= 1`; the displayed credit balance stays equal to the plan price.

This dashboard is the only place the markup is configured. The cost the backend
`API` reports to `/api/internal/billing/usage` is raw provider cost; the markup
is applied here once, when debiting the ledger. `credit_ledger.amount_micros` on
debit rows is therefore already the billed amount, and it is the single source of
truth for every cost shown to a user — the completions and usage views sum those
debit rows instead of re-applying the markup on read. No other service reads
`STRIPE_CREDIT_MARKUP`; the backend receives the value as `creditMarkup` on the
authorize response.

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
