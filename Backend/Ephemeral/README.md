# Ephemeral

Offloads oversized base64 payloads out of LLM requests.

Ephemeral is a Google Cloud Run microservice. It accepts a base64 payload (typically an inline `data:` image URL pulled from a chat completion request), stores it in a Cloudflare R2 bucket, and returns an S3 V4 presigned read URL valid for one hour. The LiteLLM API replaces the inline base64 with that URL before forwarding the request to OpenRouter, so the model fetches the asset from the link instead of consuming context on the encoded bytes.

Objects are written under `tmp/00000000-0000-0000-0000-000000000000/` and an R2 lifecycle rule deletes them one day after creation.

## API

`POST /offload`

Request body (either form):

```json
{ "data_url": "data:image/png;base64,iVBORw0KGgo..." }
```

```json
{ "data": "iVBORw0KGgo...", "content_type": "image/png" }
```

Response:

```json
{
  "url": "https://<account>.r2.cloudflarestorage.com/...&X-Amz-Signature=...",
  "expires_at": "2026-06-11T13:00:00+00:00",
  "expires_in": 3600
}
```

`GET /healthz` returns `{ "ok": true }` for startup and liveness probes.

## Configuration

All configuration is read from environment variables. Terraform injects them on the Cloud Run service.

| Variable               | Required | Default                                      | Description                                            |
| ---------------------- | -------- | -------------------------------------------- | ------------------------------------------------------ |
| `EPHEMERAL_BUCKET`     | yes      |                                              | R2 bucket that stores offloaded payloads.              |
| `R2_ACCOUNT_ID`        | yes      |                                              | Cloudflare account ID; used to derive the S3 endpoint. |
| `R2_ACCESS_KEY_ID`     | yes      |                                              | R2 S3 API access key ID.                               |
| `R2_SECRET_ACCESS_KEY` | yes      |                                              | R2 S3 API secret access key.                           |
| `R2_ENDPOINT`          | no       | `https://<account>.r2.cloudflarestorage.com` | Override the S3-compatible endpoint.                   |
| `URL_TTL_SECONDS`      | no       | `3600`                                       | Lifetime of generated presigned URLs.                  |
| `MAX_PAYLOAD_BYTES`    | no       | `26214400`                                   | Maximum decoded payload size accepted.                 |
| `OBJECT_PREFIX`        | no       | `tmp/00000000-0000-0000-0000-000000000000`   | Key prefix applied to stored objects.                  |
| `PORT`                 | no       | `8080`                                       | Listen port.                                           |

The service signs URLs locally with AWS Signature V4 using the R2 S3 API credentials, so no GCP IAM signing role is required. Generate the access key pair from the R2 dashboard (Manage R2 API Tokens) and provide it through `r2_access_key_id` / `r2_secret_access_key` (sensitive Terraform variables) or an HCP Terraform sensitive variable.

## Caller integration

The LiteLLM API (`Backend/API`) loads `ephemeral_offload_hook.py` as a LiteLLM `callbacks` entry. Its `async_pre_call_hook` scans request messages for `image_url` parts whose `url` is an inline `data:` URI longer than `EPHEMERAL_OFFLOAD_MIN_CHARS`, offloads each to this service, and swaps in the returned presigned URL. Offload failures fall back to the original inline payload so requests never break.

The API reaches a private Ephemeral service with a Google-signed identity token fetched from the metadata server (audience set to the service URL). Grant the API runtime service account `roles/run.invoker` through `invoker_members`.

| API variable                  | Default | Description                                        |
| ----------------------------- | ------- | -------------------------------------------------- |
| `EPHEMERAL_URL`               |         | Base URL of the Ephemeral service. Empty disables. |
| `EPHEMERAL_OFFLOAD_MIN_CHARS` | `10000` | Minimum data-URL length before offloading.         |
| `EPHEMERAL_TIMEOUT_SECONDS`   | `30`    | Offload request timeout.                           |

## Local run

```
pip install -r requirements.txt
EPHEMERAL_BUCKET=my-bucket R2_ACCOUNT_ID=<account> R2_ACCESS_KEY_ID=<key> R2_SECRET_ACCESS_KEY=<secret> uvicorn main:app --host 0.0.0.0 --port 8080
```

## Custom domain

Terraform maps the service to `api-ephemeral.parashell.cloud` via a Cloud Run domain mapping and a proxied Cloudflare `CNAME` to `ghs.googlehosted.com`. Set `cloudflare_zone_id` and `cloudflare_api_token` (override `ephemeral_hostname` to change the host). The public URL is exported as `custom_domain_url`.

The internal LiteLLM API call should keep using the `service_url` (`*.run.app`) output as `EPHEMERAL_URL` so the identity-token audience matches the Cloud Run service and the request skips the Cloudflare proxy.

## Deploy

Pushing changes under `Backend/Ephemeral/**` to `main` triggers `.github/workflows/deploy-ephemeral.yml`, which builds and pushes the image to Artifact Registry and queues an HCP Terraform run. The workflow reuses the StripeWebhook deployment credentials (`STRIPEWEBHOOK_GCP_SA_KEY`, `STRIPEWEBHOOK_TF_API_TOKEN`) and the shared Terraform Cloud organization, targeting the `Ephemeral` workspace.

Manual apply:

```
cd terraform
terraform init
terraform apply
```
