# Local Testing:

```powershell
pnpm dev
```

# Vercel Deployment

AgentUI deploys as its own Vercel project through
`.github/workflows/deploy-agentui.yml`. The workflow runs on pushes to `main`
that touch `agentUi/**`, and can also be started manually with
`workflow_dispatch`.

## GitHub Actions Secrets

Doppler should sync these values to GitHub Actions repository secrets:

- `AGENTUI_CD_VERCEL_TOKEN`
- `AGENTUI_CD_VERCEL_ORG_ID`
- `AGENTUI_CD_VERCEL_PROJECT_ID`

## Vercel Runtime Variables

Configure these on the AgentUI Vercel project Production environment:

- `EPHEMERAL_JWT_SECRET`

Optional:

- `HOSTCONTROL_URL`
- `WORKOS_JWT_ISSUER`
- `WORKOS_JWT_AUDIENCE`
- `EPHEMERAL_JWT_ISSUER`
- `EPHEMERAL_JWT_AUDIENCE`
- `EPHEMERAL_TIMEOUT_SECONDS`
- `EPHEMERAL_OFFLOAD_MIN_CHARS`

If `EPHEMERAL_JWT_ISSUER` or `EPHEMERAL_JWT_AUDIENCE` are set here, they must
match the corresponding values on the Ephemeral backend service.

The WorkOS client id is resolved from HostControl service `wos` extra data
(`client_id`) and must not be configured separately in the AgentUI environment.
