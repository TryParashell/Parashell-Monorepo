# Cortex

Scans AI-generated code for trust & safety.

Cortex is a Google Cloud Run microservice. It accepts JSON-escaped code, runs a
Langfuse-managed prompt through an OpenRouter preset, and returns a binary safety verdict.

## API

`POST /`

Request body:

```json
{ "c": "ZGVmIGYoKToKICAgIHJldHVybiAx" }
```

`c` is the base64-encoded source code. The service decodes it, generates a 16-character
hexadecimal `agent_token`, loads the `Cortex` prompt from Langfuse (production label) with the
`agent_token` and `code` variables, and runs inference through the configured OpenRouter preset.

Responses:

- `{ "s": true }` when the model returns `0` (safe).
- `{ "v": false }` for any other model output.

`GET /healthz` returns `{ "ok": true }` for startup and liveness probes.

## Configuration

All configuration is read from environment variables. Secrets are injected from Secret Manager.

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `OPENROUTER_API_KEY` | yes | | OpenRouter API key. |
| `CORTEX_PRESET` | yes | | OpenRouter preset slug. |
| `LANGFUSE_PUBLIC_KEY` | yes | | Langfuse public key. |
| `LANGFUSE_SECRET_KEY` | yes | | Langfuse secret key. |
| `LANGFUSE_HOST` | yes | | Langfuse API host. |
| `CORTEX_PROMPT_NAME` | no | `Cortex` | Langfuse prompt name. |
| `CORTEX_PROMPT_LABEL` | no | `production` | Langfuse prompt label. |
| `OPENROUTER_BASE_URL` | no | `https://openrouter.ai/api/v1` | OpenRouter base URL. |
| `OPENROUTER_TIMEOUT_SECONDS` | no | `60` | Inference request timeout. |

## Local run

```
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8080
```

## Tests

```
python -m unittest discover -s tests
```

## Deploy

Build and push the image, then apply the Terraform configuration in `terraform/`.

```
gcloud builds submit --tag REGION-docker.pkg.dev/PROJECT/cortex/cortex:TAG
cd terraform
terraform init
terraform apply -var "image=REGION-docker.pkg.dev/PROJECT/cortex/cortex:TAG"
```

Secrets are managed through HCP Terraform (Vault Secrets). `OPENROUTER_API_KEY`,
`LANGFUSE_PUBLIC_KEY`, and `LANGFUSE_SECRET_KEY` are supplied as sensitive Terraform variables,
written to Secret Manager, and mounted into Cloud Run as environment variables. The runtime
service account is granted `secretmanager.secretAccessor` only on those secrets.

The service is private by default (`allow_unauthenticated = false`). Grant specific callers via
`invoker_members`, or set `allow_unauthenticated = true` to expose it publicly.
