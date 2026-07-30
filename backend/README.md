# Backend Deployments

Each backend service is configured for Vercel Function Container Images with a
`Dockerfile.vercel` at the service root. Keep the existing `Dockerfile` files for
local Docker runs; Vercel uses `Dockerfile.vercel` during CD.

Vercel container images listen on `PORT=80` by default unless the project
overrides `PORT` in its environment variables. `backend/API` uses the default
port. `backend/Cortex` and `backend/Ephemeral` run as non-root users, so their
Vercel projects must set `PORT=8080` in Production. Each service also has a
`.vercelignore` to keep local Vercel metadata and env files out of source
uploads.

Production CD runs from `.github/workflows/deploy-backend-containers.yml` on
pushes to `main` that touch service files under `backend/**`. The workflow only
deploys services whose directories changed, and `workflow_dispatch` can deploy
one service or all services manually.

Old container images are pruned from Vercel Container Registry by
`.github/workflows/prune-vercel-container-registry.yml`. It runs daily at
00:00 UTC and keeps the three most recent images per repository for every
service, using each service's own `<PREFIX>_CD_VERCEL_*` secrets. It can also be
run manually with `workflow_dispatch`, which requires typing `DELETE` in the
confirmation box before it will delete anything.

## GitHub Actions Secrets

Doppler should sync these values to GitHub Actions repository secrets:

- `API_CD_VERCEL_TOKEN`
- `API_CD_VERCEL_ORG_ID`
- `API_CD_VERCEL_PROJECT_ID`
- `CORTEX_CD_VERCEL_TOKEN`
- `CORTEX_CD_VERCEL_ORG_ID`
- `CORTEX_CD_VERCEL_PROJECT_ID`
- `EPHEMERAL_CD_VERCEL_TOKEN`
- `EPHEMERAL_CD_VERCEL_ORG_ID`
- `EPHEMERAL_CD_VERCEL_PROJECT_ID`
- `HUBBLE_CD_VERCEL_TOKEN`
- `HUBBLE_CD_VERCEL_ORG_ID`
- `HUBBLE_CD_VERCEL_PROJECT_ID`
- `OBSERVER_CD_VERCEL_TOKEN`
- `OBSERVER_CD_VERCEL_ORG_ID`
- `OBSERVER_CD_VERCEL_PROJECT_ID`
- `DROPSITE_CD_VERCEL_TOKEN`
- `DROPSITE_CD_VERCEL_ORG_ID`
- `DROPSITE_CD_VERCEL_PROJECT_ID`

Use project-scoped Vercel tokens when possible. The org ID is usually the same
for all three services if they live under the same Vercel team.

## Vercel Runtime Variables

These are application runtime variables and should be configured on the matching
Vercel project, not as GitHub Actions CD secrets.

`backend/API`:

- `OPENROUTER_API_KEY`
- `LITELLM_MASTER_KEY`
- `LANGFUSE_PUBLIC_KEY`
- `LANGFUSE_SECRET_KEY`
- `LANGFUSE_HOST`
- Optional: `WORKOS_JWKS_URL`, `WORKOS_JWT_ISSUER`, `WORKOS_JWT_AUDIENCE`

`backend/Cortex`:

- `PORT=8080`
- `OPENROUTER_API_KEY`
- `CORTEX_PRESET`
- `LANGFUSE_PUBLIC_KEY`
- `LANGFUSE_SECRET_KEY`
- `LANGFUSE_HOST`
- Optional: `WORKOS_JWKS_URL`, `WORKOS_JWT_ISSUER`, `WORKOS_JWT_AUDIENCE`,
  `CORTEX_PROMPT_NAME`, `CORTEX_PROMPT_LABEL`, `OPENROUTER_BASE_URL`,
  `OR_SITE_URL`, `OR_APP_NAME`, `OPENROUTER_TIMEOUT_SECONDS`

`backend/Ephemeral`:

- `PORT=8080`
- `EPHEMERAL_BUCKET`
- `R2_ACCOUNT_ID`
- `R2_ACCESS_KEY_ID`
- `R2_SECRET_ACCESS_KEY`
- `URL_TTL_SECONDS`
- `EPHEMERAL_JWT_SECRET`
- Optional: `R2_ENDPOINT`, `MAX_PAYLOAD_BYTES`, `OBJECT_PREFIX_ROOT`,
  `EPHEMERAL_JWT_ISSUER`, `EPHEMERAL_JWT_AUDIENCE`, `WORKOS_JWKS_URL`,
  `WORKOS_JWT_ISSUER`, `WORKOS_JWT_AUDIENCE`, `EPHEMERAL_ALLOWED_USERS`

`backend/Hubble`:

- `PORT=8080`
- `HUBBLE_CAMOUFOX_HEADLESS=virtual`
- `HUBBLE_PARASHELL_DOCS_BASE` (required, e.g. `https://docs.parashell.cloud`;
  the parashell-docs source has no fallback default)
- Optional: `HUBBLE_MINTLIFY_DOMAIN`, `HUBBLE_MINTLIFY_API_KEY` (the `mint_dsc_`
  assistant key that upgrades parashell-docs to the Mintlify search API; the
  default unauthenticated `llms.txt` search works without it),
  `HUBBLE_CAMOUFOX_OS`, `HUBBLE_ALLOWED_USERS`, `WORKOS_JWKS_URL`,
  `WORKOS_JWT_ISSUER`, `WORKOS_JWT_AUDIENCE`

Hubble runs a Camoufox (stealth Firefox) browser to scrape the FreeCAD forum, so
its image installs `xvfb` plus the Firefox runtime dependencies and fetches the
Camoufox browser at build time. It runs as a non-root user, so its Vercel
project must set `PORT=8080`.

`backend/Observer`:

- `PORT=8080`
- `OPENROUTER_API_KEY`
- `OBSERVER_PRESET`
- `LANGFUSE_PUBLIC_KEY`
- `LANGFUSE_SECRET_KEY`
- `LANGFUSE_HOST`
- Optional: `WORKOS_JWKS_URL`, `WORKOS_JWT_ISSUER`, `WORKOS_JWT_AUDIENCE`,
  `OBSERVER_PROMPT_NAME`, `OBSERVER_PROMPT_LABEL`, `OPENROUTER_BASE_URL`,
  `OR_SITE_URL`, `OR_APP_NAME`, `OPENROUTER_TIMEOUT_SECONDS`

Observer runs as a non-root user, so its Vercel project must set `PORT=8080`.

`backend/Dropsite`:

- `PORT=8080`
- `GITHUB_REPO` (required, as `owner/name`; the repository whose GitHub
  releases are published as the desktop autoupdate feed)
- Optional: `GITHUB_TOKEN` (raises the GitHub release-lookup rate limit),
  `DROPSITE_CACHE_TTL_SECONDS` (release cache lifetime, defaults to `300`),
  `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN` (enable per-IP rate
  limiting when both are set)

Dropsite serves the public `api8.parashell.cloud` autoupdate feed for the
desktop installers. Its `GET /latest` and `GET /check` endpoints are
unauthenticated because the installer has no user session, so they are rate
limited per client IP instead. Dropsite runs as a non-root user, so its Vercel
project must set `PORT=8080`.

`backend/Reception`:

- `PORT=8080`
- `SENTRY_DSN` (required; the Sentry project that receives agent reports and
  feature suggestions)
- Optional: `SENTRY_ORGANIZATION_URL` (adds an `event_url` search link to
  responses), `SENTRY_ENVIRONMENT` (defaults to `production`),
  `SENTRY_RELEASE`, `WORKOS_API_KEY`, `RECEPTION_EVENT_TAGS`,
  `RECEPTION_ALLOWED_USERS`, `WORKOS_JWKS_URL`, `WORKOS_JWT_ISSUER`,
  `WORKOS_JWT_AUDIENCE`, `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN`
  (enable per-user rate limiting when both are set)

Reception files every agent report and feature suggestion as a Sentry event
instead of a GitHub issue. Reception runs as a non-root user, so its Vercel
project must set `PORT=8080`.

The WorkOS client id is resolved from HostControl service `wos` extra data
(`client_id`) for all backend services and must not be configured separately in
service environments.
