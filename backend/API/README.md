# Local Testing:

```powershell
docker build -t ps-completionsapi:latest .
doppler secrets download --no-file --format docker > .env.local
docker run --rm -p 4000:4000 --env-file .env.local ps-completionsapi:latest
del .env.local
```

# Usage-based billing gate

The proxy enforces a Cursor-style credit gate through the `billing_gate`
LiteLLM callback (`billing_gate.billing_gate_instance`). Before each completion
it authorizes the user against the account dashboard, returns `402` when credits
are exhausted and overages are off, caps `max_tokens` to the remaining credit
budget so a response is cut off before it can overspend, and reports the final
completion cost back to Stripe as a metered usage event.

Environment variables:

- `INTERNAL_BILLING_SECRET` — shared secret sent as `X-Internal-Billing-Secret`
  to the dashboard internal billing endpoints. Must match the dashboard value.
  When unset, the gate is disabled entirely and no credit checks are applied.
- `BILLING_FAIL_OPEN` — when the gate is enabled but the dashboard cannot be
  reached (transport error, non-200), the gate fails **closed** by default and
  returns `503` rather than allowing unmetered traffic. Set this to
  `true`/`1`/`yes`/`on` to prefer availability and let requests through during a
  billing outage.
- `ACCOUNT_DASHBOARD_URL` — optional override for the dashboard base URL. When
  unset it is resolved from the HostControl `app` service.
- `LITELLM_CONFIG_PATH` — optional path to the generated LiteLLM config used to
  load per-model pricing. Defaults to `/app/generated_config.yaml`. Models
  absent from the price map, or present without a parseable output price, are
  rejected (`502 model_not_priced`) when overages are off; genuinely free
  models (explicit `0` price) are allowed uncapped.
