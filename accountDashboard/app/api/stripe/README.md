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
| `customer.subscription.deleted` | Expires the customer's remaining **plan** ledger balance (promo lots are preserved).   |
| `invoice.paid`                  | Grants the plan's monthly included credits into the `plan` ledger bucket.              |
| `billing.credit_grant.created`  | Mirrors a promotional monetary credit grant into a `promo:<id>` ledger lot.            |
| `billing.credit_grant.updated`  | Expires the mirrored `promo:<id>` lot when the grant is voided.                        |

Any other event type is acknowledged with `200` and recorded for idempotency, but has
no side effect.

## Stripe Dashboard endpoint configuration

Enable exactly these event types on the webhook endpoint
(Developers → Webhooks → your endpoint → Select events):

- `checkout.session.completed`
- `customer.subscription.created`
- `customer.subscription.updated`
- `customer.subscription.deleted`
- `invoice.paid`
- `billing.credit_grant.created`
- `billing.credit_grant.updated`

## Promotional / demo credits

Promotional credits are granted from the Stripe Dashboard, not from code:
Customers → open the customer → **Credit grants → Create credit grant**, with
category **Promotional**, a **monetary** amount in **USD**, and an **expiry** set to
one month out. That action fires `billing.credit_grant.created`, which this endpoint
mirrors into the local ledger:

- Only **promotional**, **monetary**, **USD** grants are mirrored. The grant is stored
  as a `grant` entry in its own bucket `promo:<credit_grant_id>` with the grant's
  `expires_at`, keyed by `promo_grant_<credit_grant_id>` for idempotency.
- The customer is linked to the local user on the same event, so a demo user who never
  subscribed still has an attributable balance.
- Promotional lots are **spent before** plan/free credits, soonest-expiry first
  (`allocatePromoFirst` in `lib/ledger.ts`).
- A promotional lot stops counting toward the spendable balance at its `expires_at`
  with no scheduled job: `computeSpendableMicros` excludes expired lots at read time.
- Voiding the grant in Stripe fires `billing.credit_grant.updated` with `voided_at`,
  which writes an `expire` entry (keyed `promo_void_<credit_grant_id>`) zeroing the lot
  immediately.
- Subscription renewal (`subscription_cycle`) and cancellation
  (`customer.subscription.deleted`) only expire the `plan` bucket, so an unexpired promo
  lot survives a renewal or cancellation and keeps its own one-month clock.

## Credit-grant semantics

`invoice.paid` is the trigger for issuing the plan's `includedCredits` (defined in
`lib/plans.ts`). The behaviour is deliberate:

- Only invoices whose `billing_reason` is `subscription_create` or
  `subscription_cycle` grant credits. This covers the first invoice and every renewal,
  including the `$0` invoice of the free (Hobby) plan, while ignoring proration and
  one-off invoices.
- The plan is resolved from the subscription's line-item price ids. If no managed plan
  matches, no credits are granted.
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

Exercise the promotional-credit path with:

```bash
stripe trigger billing.credit_grant.created
stripe trigger billing.credit_grant.updated
```
