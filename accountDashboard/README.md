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

`STRIPE_OVERAGE_PRICE_ID` must reference a metered price backed by a Stripe
Billing Meter. Usage is reported as meter events valued in cents, so configure
the overage price at one cent per unit (`unit_amount: 1`) with sum aggregation
so metered cost tracks actual model cost one-to-one and monetary credit grants
draw down exactly. `STRIPE_OVERAGE_METER_EVENT_NAME` overrides the meter event
name; when unset it is resolved from the price's attached meter.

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
