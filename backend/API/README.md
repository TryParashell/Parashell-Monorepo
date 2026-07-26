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
are exhausted, caps `max_tokens` to the remaining credit budget so a response is
cut off before it can overspend, and reports the final completion cost back to
the account dashboard to debit the credit ledger.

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
  rejected (`502 model_not_priced`); genuinely free models (explicit `0` price)
  are allowed uncapped.
- `OPENROUTER_API_KEY` — used to fetch models at startup and to read
  authoritative per-generation cost from `GET /api/v1/generation`.

## Cost Resolution

Billed cost is always the amount OpenRouter reports for the generation. There is
no estimate and no fallback: if OpenRouter does not report a cost, nothing is
billed and an error is logged naming the model, generation id, and usage object.

`startup.py` sets `extra_body: {"usage": {"include": true}}` on every model, so
the completion response carries the cost and no second request is needed.
`_authoritative_cost` reads it from the response usage:

- `usage.cost` is what OpenRouter charged the account.
- `cost_details.upstream_inference_cost` is what the upstream provider charged.
  It is null on non-BYOK requests and populated on BYOK, where `usage.cost` is
  only OpenRouter's fee, so the two are summed rather than gated on `is_byok`
  (LiteLLM does not always map that flag).
- When `upstream_inference_cost` is null but the split
  `upstream_inference_prompt_cost` and `upstream_inference_completions_cost`
  fields are present, those are summed instead.

LiteLLM's `_hidden_params.response_cost` is deliberately ignored. It prices
cached tokens at the full input rate, which is what produced the original
overcharge.

For streamed completions the cost is captured from the usage chunk before the
response is stripped, since the strip would otherwise remove it before it is
read.

Cost is stripped from responses unless the caller is first-party, proven by an
`X-Internal-Billing-Secret` header matching `INTERNAL_BILLING_SECRET`.
`_hidden_params.response_cost` is always stripped.

Callers may send `X-Parashell-Chat-Id` and `X-Parashell-Message-Id`; both are
forwarded to the dashboard usage endpoint and recorded in `credit_ledger`
metadata so spend can be attributed to the assistant message that caused it.
