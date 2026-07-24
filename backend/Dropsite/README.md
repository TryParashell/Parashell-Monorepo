# Dropsite

Public autoupdate feed for the Parashell desktop installers. Dropsite reads the
latest GitHub release for the configured repository and returns structured
version information (major, minor, patch, tag, notes, and the Windows installer
download URL) so the NSIS installer and the desktop app can detect and prompt
for updates.

Dropsite accepts the current application and installer build version and returns
only an exact Parashell Windows x86-64 installer. The release must include a
positive asset size and a matching `<installer>.exe-SHA256.txt` sidecar. The
response includes the checksum URL and installer build so clients can stage,
verify, and compare rebuilt installers safely. Releases without this complete
contract return `502` instead of falling back to another binary or an HTML page.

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
- `GET /appcast.xml` — a Sparkle appcast feed for the macOS app. It selects the
  latest release's signed macOS disk images (`Parashell_<tag>-macOS<major>-<arch>.dmg`)
  and emits one `<item>` per image, carrying `sparkle:version`,
  `sparkle:minimumSystemVersion`, and an `<enclosure>` with the download URL,
  `length`, and the EdDSA `sparkle:edSignature` read from the image's
  `<image>.sparkle.json` sidecar asset. A release must publish both the disk
  image and its signature sidecar, otherwise the feed returns `502`.

`current` accepts `1.2.3`, `v1.2.3`, `1.2` (missing patch is treated as
`0`), or `1.2.3.4` where the fourth component is the installer build.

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
