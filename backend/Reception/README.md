# Reception

Intake for agent-reported Parashell software issues and feature requests.
Accepts authenticated `PUT /report` and `PUT /suggest` calls, validates the
payload, resolves the requester's email from their WorkOS identity, and files
the result as a Sentry event.

## Endpoints

- `GET /healthz` — liveness probe.
- `PUT /report` — file a software issue report. Requires `Authorization: Bearer <WorkOS access token>`.
- `PUT /suggest` — file a feature request. Requires `Authorization: Bearer <WorkOS access token>`.

Both endpoints return the accepted Sentry `event_id`, an `event_url` search link
when `SENTRY_ORGANIZATION_URL` is configured, and the resolved reporter email.

## Environment

| Variable                    | Required | Purpose                                                                                 |
| --------------------------- | -------- | --------------------------------------------------------------------------------------- |
| `SENTRY_DSN`                | yes      | DSN of the Sentry project that receives reports and suggestions.                        |
| `SENTRY_ORGANIZATION_URL`   | no       | Sentry org base URL used to build `event_url` search links.                             |
| `SENTRY_ENVIRONMENT`        | no       | Environment tag on filed events. Defaults to `production`.                              |
| `SENTRY_RELEASE`            | no       | Release tag on filed events.                                                            |
| `WORKOS_API_KEY`            | no       | Enables server-side email lookup when the access token has no `email` claim.            |
| `RECEPTION_EVENT_TAGS`      | no       | Comma-separated `key=value` tags applied to every event.                                |
| `RECEPTION_ALLOWED_USERS`   | no       | Comma-separated WorkOS user ids allowed to report. Empty means all authenticated users. |
| `WORKOS_JWKS_URL`           | no       | Overrides the derived JWKS URL.                                                         |
| `WORKOS_JWT_ISSUER`         | no       | Overrides the expected token issuer.                                                    |
| `WORKOS_JWT_AUDIENCE`       | no       | Enables audience verification when set.                                                 |
| `HOSTCONTROL_URL`           | no       | Overrides the HostControl document URL.                                                 |
| `UPSTASH_REDIS_REST_URL`    | no       | Enables per-user rate limiting when set together with the token.                        |
| `UPSTASH_REDIS_REST_TOKEN`  | no       | Upstash Redis REST token for rate limiting.                                             |

## Local Testing

```powershell
doppler run -- uv run uvicorn main:app --port 8090
```
