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

| Variable                     | Required | Default                        | Description                |
| ---------------------------- | -------- | ------------------------------ | -------------------------- |
| `OPENROUTER_API_KEY`         | yes      |                                | OpenRouter API key.        |
| `CORTEX_PRESET`              | yes      |                                | OpenRouter preset slug.    |
| `LANGFUSE_PUBLIC_KEY`        | yes      |                                | Langfuse public key.       |
| `LANGFUSE_SECRET_KEY`        | yes      |                                | Langfuse secret key.       |
| `LANGFUSE_HOST`              | yes      |                                | Langfuse API host.         |
| `CORTEX_PROMPT_NAME`         | no       | `Cortex`                       | Langfuse prompt name.      |
| `CORTEX_PROMPT_LABEL`        | no       | `production`                   | Langfuse prompt label.     |
| `OPENROUTER_BASE_URL`        | no       | `https://openrouter.ai/api/v1` | OpenRouter base URL.       |
| `OPENROUTER_TIMEOUT_SECONDS` | no       | `60`                           | Inference request timeout. |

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

Deployment is normalised with the other Parashell backends (Ephemeral, StripeWebhook):
push to `main` (or run the **Deploy Cortex** workflow) builds and pushes the image to
Artifact Registry and queues an HCP Terraform run for the `Cortex` workspace.

The Terraform configuration in `terraform/` resolves the `image_name:image_tag` to its
current Artifact Registry digest, so re-pushing the same tag still rolls out a new revision.

```
cd terraform
terraform init
terraform apply
```

Secrets (`OPENROUTER_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`,
`google_credentials`, `cloudflare_api_token`) are synced from Doppler into the HCP Terraform
workspace as `TF_VAR_*` values, written to Secret Manager, and mounted into Cloud Run. The
runtime service account is granted `secretmanager.secretAccessor` only on those secrets.

The service is reachable at `https://api-cortex.parashell.cloud/`, the hostname declared in
HostControl (`hostcontrol.parashell.cloud`). The default `run.app` URL is disabled; traffic is
served through the Cloudflare-proxied custom domain only. The service is private by default
(`allow_unauthenticated = false`); grant the completions API runtime service account through
`invoker_members`.
