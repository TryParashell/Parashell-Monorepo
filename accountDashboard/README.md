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
- `HCAPTCHA_SECRET`

Optional:

- `NEXT_PUBLIC_WORKOS_REDIRECT_URI`
- `STRIPE_OVERAGE_METER_EVENT_NAME`
- `STRIPE_CREDIT_MARKUP` (default `1.25`)
- `STRIPE_OVERAGE_MARKUP` (default: same as `STRIPE_CREDIT_MARKUP`)
- `STRIPE_METER_UNITS_PER_USD` (default `1000000`)
- `BILLING_RECONCILIATION_TOLERANCE_USD` (default `0.01`)
- `BILLING_LEDGER_BACKFILLED` — must be `true` in production before the ledger
  read paths (`getCreditBalance`, `/authorize`, billing UI) are trusted. Set it
  only after the one-time backfill has committed; the app fails closed
  otherwise (see Cutover).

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
debit reports `applied: false`. Each `overage_debit` entry carries a `metered`
flag in its metadata that is set only after Stripe accepts the meter event, and
`/usage` meters an overage exactly when it is not yet flagged — so a duplicate of
an already-metered overage is skipped (never double-billing invoiced overage,
since Stripe's `identifier` dedup is only a rolling window), while a retry of an
overage that was recorded but whose earlier meter call failed (e.g. a `500`
after the ledger committed) is re-metered instead of silently dropped. The
ledger is the durable idempotency boundary for both directions. On a paid-invoice renewal (`invoice.paid` /
`subscription_cycle`), the previous cycle's leftover balance is expired
(rollover is off) and the new allotment granted in a **single transaction**, so
a concurrent debit sees either the old balance or the fully-renewed balance —
never a zero-balance gap that would misprice in-cycle usage as overage or
hard-block a non-overage plan.

The ledger is the sole source of truth: `getCreditBalance`, `/authorize`, and
`/usage` all read and write it, and only the overage portion of usage is metered
to Stripe (for invoicing). Stripe's credit-grant balance is no longer read at
runtime.

Exhaustion behavior is per tier: free (`Hobby`) is a hard block at zero
(`402`); paid tiers hard-block unless the user has overages enabled, in which
case beyond-allotment usage is allowed and metered to Stripe.

Included credits equal the plan price in dollar-equivalent credits, and
on-demand (overage) usage bills at the same rate as included usage by default:
`STRIPE_OVERAGE_MARKUP` falls back to `STRIPE_CREDIT_MARKUP` when unset, so the
markup a customer pays does not jump once they cross the included allotment.
Set `STRIPE_OVERAGE_MARKUP` explicitly only to charge on-demand at a different
rate.

On-demand usage is governed by a per-user monthly spend limit
(`users.monthly_overage_limit_micros`, null = no user-selected limit). `POST
/api/settings/overages` accepts `{ enabled, monthlyLimitUsd }` where
`monthlyLimitUsd` is a non-negative dollar cap or `null` to remove the cap. The
effective limit is the lower of that preference and the server-side plan risk
ceiling. These plan ceilings are intentionally not sent to the dashboard UI.
The effective limit is enforced on the money path inside `debitUsage`: the
overage portion of a debit is capped to the remaining headroom for the current
cycle (limit minus overage already recorded this cycle, computed from the locked
ledger rows), and anything beyond the cap is reported as
`overageBlockedMicros` rather than billed.
Blocking is intentional: the spend limit is the customer's authorized ceiling,
so usage beyond the remaining headroom is deliberately **not** metered — we never
bill past what the user opted into. `/authorize` turns overages off at the cap so
the pre-call gate stops further service; the `debitUsage` cap is only the
backstop for a request already in flight as the cap is crossed, and it logs
`overage_blocked_by_spend_limit` so the blocked amount is observable rather than
silently dropped.
`authorizeUsage` surfaces `overageLimitUsd`, `overageUsedUsd`, and
`overageRemainingUsd`, and once the cap is reached the decision reason is
`spend_limit` and overages are treated as off so the pre-call gate hard-blocks
further usage — no surprise on-demand charges past the cap.

Each paid plan's Stripe metered subscription item also has a usage billing
threshold at 75% of the customer's effective overage ceiling — the lower of
their configured monthly limit and the plan hard cap, matching the ceiling that
gates metering in `debitUsage`. Basing the threshold on the effective limit
(rather than the plan hard cap) keeps it reachable: a customer who caps their
spend below 75% of the hard cap would otherwise never trip a hard-cap threshold,
so no threshold invoice would ever finalize. Stripe finalizes and automatically
charges a threshold invoice when that usage is reached, without resetting the
monthly service period. The threshold is installed on subscription create and
update webhooks, when a customer enables overages or changes their spend limit,
during plan changes, and by the reconciliation endpoint for pre-existing
subscriptions.

Customers can also settle accrued overage on demand from the dashboard
(`POST /api/settings/overages/settle`). This issues an invoice immediately for
the current cycle's unsettled overage through Stripe's subscription-invoice rail
(`invoices.create({ customer, subscription })` + finalize), so the accrued
metered usage is billed once and deduped against the cycle invoice — never
double-billed. While that settlement invoice is outstanding, `authorizeUsage`
returns `settlement_due` and blocks all usage. On `invoice.paid` a positive
`overage_settlement` ledger entry is recorded, which nets against `overage_debit`
for headroom purposes only (reconciliation and the meter still track gross
overage), so the customer's overage headroom resets and usage resumes. An empty
invoice is voided and treated as "nothing to settle" (safe no-op). The
`overage_settlement` entry is excluded from the spendable balance, so it never
becomes usable credit.

Payment state gates marginal-cost service: `past_due` immediately disables new
overage while Stripe retries the failed threshold invoice, but already-paid
credits remain usable. Configure Stripe Billing Revenue Recovery to use Smart
Retries and transition exhausted retries to `unpaid`; `unpaid` revokes all AI
token access until the invoice is paid and Stripe returns the subscription to
`active`. A successful payment automatically re-enables overage if the customer
preference is still on and the monthly hard ceiling has not been reached.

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
3. Only after the backfill commits, set `BILLING_LEDGER_BACKFILLED=true` on the
   production environment and then deploy. In production the ledger read paths
   fail closed until this is set, so an accidental deploy against an
   un-backfilled ledger errors loudly instead of silently reading every balance
   as `0`.
4. Periodically call `POST /api/internal/billing/reconcile` per customer
   (internal secret required) to compare ledger overage against Stripe metered
   usage; drift beyond the tolerance is logged as an error.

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
is exhausted, further usage bills at `STRIPE_OVERAGE_MARKUP`, which defaults to
`STRIPE_CREDIT_MARKUP` so on-demand costs the same as included usage. Usage that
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
