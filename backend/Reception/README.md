# Reception

Intake for agent-reported Parashell software issues and feature requests.
Accepts authenticated `PUT /report` and `PUT /suggest` calls, validates the
payload, resolves the requester's email from their WorkOS identity, and files
the result as a markdown GitHub issue.

## Endpoints

- `GET /healthz` — liveness probe.
- `PUT /report` — file a software issue report. Requires `Authorization: Bearer <WorkOS access token>`.
- `PUT /suggest` — file a feature request. Requires `Authorization: Bearer <WorkOS access token>`.

## Environment

| Variable                  | Required | Purpose                                                                                 |
| ------------------------- | -------- | --------------------------------------------------------------------------------------- |
| `GITHUB_TOKEN`            | yes      | Token authorized to open issues in the target repo.                                     |
| `GITHUB_REPO`             | yes      | Target repository as `owner/name`.                                                      |
| `WORKOS_API_KEY`          | no       | Enables server-side email lookup when the access token has no `email` claim.            |
| `RECEPTION_ISSUE_LABELS`  | no       | Comma-separated extra labels applied to every issue.                                    |
| `RECEPTION_ALLOWED_USERS` | no       | Comma-separated WorkOS user ids allowed to report. Empty means all authenticated users. |
| `WORKOS_JWKS_URL`         | no       | Overrides the derived JWKS URL.                                                         |
| `WORKOS_JWT_ISSUER`       | no       | Overrides the expected token issuer.                                                    |
| `WORKOS_JWT_AUDIENCE`     | no       | Enables audience verification when set.                                                 |
| `HOSTCONTROL_URL`         | no       | Overrides the HostControl document URL.                                                 |

## Local Testing

```powershell
doppler run -- uv run uvicorn main:app --port 8090
```
