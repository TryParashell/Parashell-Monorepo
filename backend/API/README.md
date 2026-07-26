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

Billed cost is OpenRouter's actual charge, never a local estimate, whenever it
can be obtained. `_authoritative_cost` resolves in this order:

1. Inline `usage.cost` on the response. On BYOK requests
   `cost_details.upstream_inference_cost` is added, because there `usage.cost` is
   only OpenRouter's fee and the provider charge is the upstream figure. The
   upstream term is gated on `is_byok` so non-BYOK requests are not double
   counted.
2. `GET https://openrouter.ai/api/v1/generation?id=<gen-id>`, summing
   `total_cost` with `upstream_inference_cost` under the same BYOK rule. This
   path exists because LiteLLM does not surface `usage.cost` on streaming
   responses, so for streamed completions it is the primary source. It retries on
   `404` since generation stats lag the response.
3. Local token math from the generated config, which applies
   `cache_read_input_token_cost` to `prompt_tokens_details.cached_tokens`.
4. LiteLLM's `response_cost`, last because it prices cached tokens at the full
   input rate and therefore overcharges cached traffic.

Every fall-through past step 2 logs an error naming the model and generation id.

Cost is stripped from responses unless the caller is first-party, proven by an
`X-Internal-Billing-Secret` header matching `INTERNAL_BILLING_SECRET`.
`_hidden_params.response_cost` is always stripped.

Callers may send `X-Parashell-Chat-Id` and `X-Parashell-Message-Id`; both are
forwarded to the dashboard usage endpoint and recorded in `credit_ledger`
metadata so spend can be attributed to the assistant message that caused it.
