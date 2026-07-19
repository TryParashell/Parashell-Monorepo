# Stripe webhooks (`/api/stripe`)

This directory holds the server-to-server Stripe integration endpoints. Unlike the
user-facing billing routes (`/api/checkout`, `/api/portal`), these are called by
Stripe itself and are authenticated by signature verification, not by a user session.

## Endpoint

### `POST /api/stripe/webhook`

The single specialized webhook receiver. Configure this URL in the Stripe Dashboard
(Developers → Webhooks) as `https://<app-domain>/api/stripe/webhook`.

- **Runtime**: Node.js (`runtime = "nodejs"`), dynamic, never cached. The raw request
  body is required for signature verification, so the handler reads `request.text()`
  before parsing.
- **Authentication**: every request is verified with
  `stripe.webhooks.constructEventAsync(payload, signature, STRIPE_WEBHOOK_SECRET)`.
  A missing `stripe-signature` header or a failed verification returns `400` and the
  event is never processed.
- **Proxy exemption**: the app's authkit proxy (`proxy.ts`) runs `middlewareAuth`,
  which redirects unauthenticated requests on protected paths to WorkOS sign-in.
  Stripe authenticates by signature, not by session, so `/api/stripe/webhook` is
  listed in `unauthenticatedPaths`. Without that entry the proxy answers Stripe with a
  `303` redirect and the handler never runs. Any new Stripe webhook path under
  `/api/stripe/*` must be added to `unauthenticatedPaths` the same way.
- **Idempotency**: Stripe redelivers events on retries. Each event id is recorded in
  the `stripe_webhook_events` table:
  - The id is inserted as a lock (`onConflictDoNothing`). A fresh insert is processed.
  - A row that already exists and is marked `processed` is acknowledged as a duplicate
    (`200`, no side effects).
  - A row that exists but is not yet `processed` (a prior delivery failed mid-flight)
    is reprocessed. All side effects also carry Stripe idempotency keys, so
    reprocessing never double-applies.
  - The row is marked `processed` only after the handler succeeds. If processing
    throws, the endpoint returns `500` so Stripe retries the delivery.

## Handled events

| Event                           | Action                                                                                 |
| ------------------------------- | -------------------------------------------------------------------------------------- |
| `checkout.session.completed`    | Links the Stripe customer to the local user (via the customer's `workos_id` metadata). |
| `customer.subscription.created` | Links the customer and configures the paid plan's metered invoice threshold.           |
| `customer.subscription.updated` | Links the customer and keeps the paid plan's metered invoice threshold in sync.        |
| `customer.subscription.deleted` | Voids the customer's active Stripe credit grants.                                      |
| `invoice.paid`                  | Grants the plan's monthly included credits as a Stripe billing credit grant.           |

Any other event type is acknowledged with `200` and recorded for idempotency, but has
no side effect.

## Credit-grant semantics

`invoice.paid` is the trigger for issuing the plan's `includedCredits` (defined in
`lib/plans.ts`). The behaviour is deliberate:

- Only invoices whose `billing_reason` is `subscription_create` or
  `subscription_cycle` grant credits. This covers the first invoice and every renewal,
  including the `$0` invoice of the free (Hobby) plan, while ignoring proration and
  one-off invoices.
- The plan is resolved from the subscription's line-item price ids. If no managed plan
  matches (for example an overage-only invoice), no credits are granted.
- Credits are issued as a `promotional`, `monetary` grant in USD, scoped to `metered`
  prices (matching the balance read in `lib/credits.ts`), and expire at the
  subscription's current period end so each cycle's allotment resets rather than
  accumulating.
- The grant uses the idempotency key `plan_credits_<invoice_id>`, so redelivered
  `invoice.paid` events for the same invoice never grant twice.

## Required environment

- `STRIPE_SECRET_KEY` — Stripe API client.
- `STRIPE_WEBHOOK_SECRET` — signing secret for this endpoint's signature verification.
- `DATABASE_URL` — Postgres connection for the idempotency store and user linkage.

## Local testing

```bash
stripe listen --forward-to localhost:3000/api/stripe/webhook
stripe trigger invoice.paid
stripe trigger customer.subscription.deleted
```

Use the signing secret printed by `stripe listen` as `STRIPE_WEBHOOK_SECRET` while
testing locally.
