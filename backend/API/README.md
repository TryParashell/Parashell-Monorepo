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
  authoritative per-generation cost from `GET /api/v1/generation` when the
  streamed usage does not carry one.

## Cost Resolution

Billed cost is always the amount OpenRouter reports for the generation. There is
a bounded local estimate only as a last resort, and if nothing resolves, nothing
is billed and an error is logged naming the model, generation id, and usage
object.

`startup.py` sets `extra_body: {"usage": {"include": true}}` on every model and
`general_settings.always_include_stream_usage: true`, so both buffered and
streamed responses carry the OpenRouter usage object. Cost is resolved in this
order:

1. The provider cost carried on the response/chunk `usage`:
   - `usage.cost` is what OpenRouter charged the account.
   - `cost_details.upstream_inference_cost` is what the upstream provider
     charged. It is null on non-BYOK requests and populated on BYOK, where
     `usage.cost` is only OpenRouter's fee, so the two are summed rather than
     gated on `is_byok` (LiteLLM does not always map that flag).
   - When `upstream_inference_cost` is null but the split
     `upstream_inference_prompt_cost` and `upstream_inference_completions_cost`
     fields are present, those are summed instead.
2. `_hidden_params`: LiteLLM propagates the streamed OpenRouter cost into
   `_hidden_params["additional_headers"]["llm_provider-x-litellm-response-cost"]`
   and the aggregated usage into `_hidden_params["usage"]`. This covers the case
   where the SSE usage chunk was folded into hidden params instead of a chunk.
3. `GET https://openrouter.ai/api/v1/generation?id=<gen-id>`, which returns
   `total_cost` and `upstream_inference_cost` for the generation. The generation
   id is captured from the first chunk that carries it, because the trailing
   usage chunk may not repeat it. This lookup runs out of band after the
   response has been handed to the client, retries while the generation is not
   yet queryable, and is bounded by a total deadline. Results are cached per
   generation id.
4. The configured per-token price for the model, applied to the reported token
   counts with cached tokens discounted at the cache-read rate.

LiteLLM's `_hidden_params.response_cost` is deliberately ignored. It prices
cached tokens at the full input rate, which is what produced the original
overcharge.

### LiteLLM version sensitivity

No published LiteLLM version reports the BYOK cost correctly, so step 3 is load
bearing rather than a rare fallback. Measured against the real streaming
handler with an OpenRouter usage chunk sent after `finish_reason`:

| LiteLLM | `usage.cost` on chunk | `cost_details.upstream_inference_cost` |
| --- | --- | --- |
| 1.77.7 – 1.93.1 | dropped (`None`) | dropped (`None`) |
| 1.94.0 – 1.95.0 | preserved | dropped (`None`) |

`upstream_inference_cost` has never appeared anywhere in LiteLLM's source, at
any version from 1.77.7 to 1.95.0, so on BYOK the only value LiteLLM can
surface is OpenRouter's platform fee — `0` for the first 1M BYOK requests per
month. Billing BYOK traffic from LiteLLM alone would therefore bill nothing,
which is why the generation-endpoint lookup exists.

Downgrading does not help: no earlier version carried the field either, and
below 1.94.0 even `usage.cost` is dropped, so *every* stream would need the
generation lookup instead of only BYOK ones. 1.94.0 or newer is the cheapest
option because credit-mode streams resolve from the chunk with no extra
request.

When LiteLLM does gain `upstream_inference_cost` support, step 1 starts
resolving BYOK cost directly and the generation lookup becomes a true
fallback. Nothing needs to change for that to work — the chain already prefers
the cheaper source. `test_litellm_still_lacks_upstream_inference_cost_support`
in `tests/test_billing.py` fails once the installed LiteLLM adds the field, as
a prompt to re-measure the table above and simplify if warranted.

The gate does not depend on a specific LiteLLM version: the resolution chain
above bills the correct amount on 1.77.7 through 1.95.0. The
`litellm>=1.94.0` constraint in `pyproject.toml` only pins the version used by
the test suite. **The runtime version is set by the `litellm/litellm:main-latest`
base image in the `Dockerfile`, not by `uv.lock`** — LiteLLM is a `dev`
dependency and the image builds with `uv sync --no-dev --inexact`, which
deliberately leaves the base image's LiteLLM in place.

For streamed completions the cost is captured from every chunk before the
response is stripped, since the strip would otherwise remove it before it is
read.

Cost is stripped from responses unless the caller is first-party, proven by an
`X-Internal-Billing-Secret` header matching `INTERNAL_BILLING_SECRET`.
`_hidden_params.response_cost` is always stripped.

Callers may send `X-Parashell-Chat-Id` and `X-Parashell-Message-Id`; both are
forwarded to the dashboard usage endpoint and recorded in `credit_ledger`
metadata so spend can be attributed to the assistant message that caused it.
