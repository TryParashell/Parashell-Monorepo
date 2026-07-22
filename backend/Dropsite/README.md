# Dropsite

Public autoupdate feed for the Parashell desktop installers. Dropsite reads the
latest GitHub release for the configured repository and returns structured
version information (major, minor, patch, tag, notes, and the Windows installer
download URL) so the NSIS installer and the desktop app can detect and prompt
for updates.

Responses are cached in-process for a short window to avoid GitHub rate limits,
and requests are rate limited per client IP when an Upstash Redis backend is
configured. The endpoints are unauthenticated because they are called by the
installer, which has no user session.

## Endpoints

- `GET /healthz` — liveness probe.
- `GET /latest` — the latest release as a JSON `ReleaseInfo` document.
- `GET /check?current=<version>` — compares `current` against the latest
  release and returns `update_available`, the normalized current version, and
  the latest `ReleaseInfo`.

`current` accepts `1.2.3`, `v1.2.3`, or `1.2` (missing patch is treated as `0`).

## Environment

| Variable                     | Required | Purpose                                                            |
| ---------------------------- | -------- | ------------------------------------------------------------------ |
| `GITHUB_REPO`                | yes      | Repository whose releases are published, as `owner/name`.          |
| `GITHUB_TOKEN`               | no       | Raises the GitHub API rate limit for the release lookup.           |
| `DROPSITE_CACHE_TTL_SECONDS` | no       | Release cache lifetime in seconds. Defaults to `300`.              |
| `UPSTASH_REDIS_REST_URL`     | no       | Enables per-IP rate limiting. Requires `UPSTASH_REDIS_REST_TOKEN`. |
| `UPSTASH_REDIS_REST_TOKEN`   | no       | Upstash Redis REST token used alongside `UPSTASH_REDIS_REST_URL`.  |

## Local Testing

```powershell
doppler run -- uv run uvicorn main:app --port 8091
```
