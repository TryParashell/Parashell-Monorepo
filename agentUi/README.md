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
- `INTERNAL_BILLING_SECRET`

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

## Usage Metering

AgentUI does not compute or store model cost. It sends `X-Parashell-Chat-Id` and
`X-Parashell-Message-Id` on every completions request so the backend `API` proxy
can attribute each LLM call's spend to the assistant message it belongs to. One
assistant turn issues several proxy calls when tools run, and each is reported
separately against the same message id.

`INTERNAL_BILLING_SECRET` marks those requests as first-party and must match the
value on the backend `API` and accountDashboard services. Without it the proxy
still bills correctly, but strips provider cost from the response.

Cost shown in the dashboard comes from `credit_ledger`, which is the single
source of truth. AgentUI writes only token counts and the resolved model id onto
the `chat_completions` row.
