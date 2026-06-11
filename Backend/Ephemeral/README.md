# Ephemeral

Offloads oversized base64 payloads out of LLM requests.

Ephemeral is a Google Cloud Run microservice. It accepts a base64 payload (typically an inline `data:` image URL pulled from a chat completion request), stores it in a Cloud Storage bucket, and returns a V4 presigned read URL valid for one hour. The LiteLLM API replaces the inline base64 with that URL before forwarding the request to OpenRouter, so the model fetches the asset from the link instead of consuming context on the encoded bytes.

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
  "url": "https://storage.googleapis.com/...&X-Goog-Signature=...",
  "expires_at": "2026-06-11T13:00:00+00:00",
  "expires_in": 3600
}
```

`GET /healthz` returns `{ "ok": true }` for startup and liveness probes.

## Configuration

All configuration is read from environment variables. Terraform injects them on the Cloud Run service.

| Variable            | Required | Default    | Description                                          |
| ------------------- | -------- | ---------- | ---------------------------------------------------- |
| `EPHEMERAL_BUCKET`  | yes      |            | Cloud Storage bucket that stores offloaded payloads. |
| `GCS_SIGNER_SA`     | yes      |            | Service account email used to sign URLs via IAM.     |
| `URL_TTL_SECONDS`   | no       | `3600`     | Lifetime of generated presigned URLs.                |
| `MAX_PAYLOAD_BYTES` | no       | `26214400` | Maximum decoded payload size accepted.               |
| `OBJECT_PREFIX`     | no       | `offload`  | Key prefix applied to stored objects.                |
| `PORT`              | no       | `8080`     | Listen port.                                         |

The runtime service account signs URLs through the IAM `signBlob` API, so it is granted `roles/iam.serviceAccountTokenCreator` on itself and `roles/storage.objectAdmin` on the bucket. No service account key file is required.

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
EPHEMERAL_BUCKET=my-bucket GCS_SIGNER_SA=signer@project.iam.gserviceaccount.com uvicorn main:app --host 0.0.0.0 --port 8080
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
