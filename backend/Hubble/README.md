# Hubble

Context gathering for the Parashell agent. Exposes WorkOS-authenticated routes
that let the agent search the Parashell documentation and the FreeCAD community
forum, then read the full text of a chosen article or forum topic. It exists so
the agent can ground itself in verified information whenever it is unsure about a
FreeCAD-compatible API or when an API call fails and it needs to retry.

## Endpoints

- `GET /healthz` — liveness probe.
- `POST /gather-context` — search one or more sources. Requires `Authorization: Bearer <WorkOS access token>`.
- `POST /get-article` — read the full text of a result. Requires `Authorization: Bearer <WorkOS access token>`.
- `POST /web-search` — search the live web via Exa. Requires `Authorization: Bearer <WorkOS access token>`.
- `POST /web-fetch` — read the cleaned text of a web page via Exa. Requires `Authorization: Bearer <WorkOS access token>`.

### `POST /gather-context`

```json
{
  "source": "parashell-docs,freecad-forum",
  "keywords": "brep,failed,operation",
  "limit": 20
}
```

- `source` — comma-separated, 1–25 values from `parashell-docs`,
  `existing-freecad-docs`, `freecad-forum`.
- `keywords` — comma-separated search terms (1–25).
- `limit` — results per source, 1–100, default 20.

Each source returns ranked summaries with an `id`. Pass an `id` to
`/get-article`. `existing-freecad-docs` is not implemented yet and returns an
`available: false` entry.

### `POST /get-article`

```json
{
  "source": "freecad-forum",
  "article": "topic:96658",
  "char_limit_overide": false,
  "limit": 20,
  "page": 1
}
```

- `source` — one of the three sources.
- `article` — an id from `/gather-context`. For `freecad-forum` this is a topic
  id (`topic:96658` or `96658`) or a post id (`post:824079`); for
  `parashell-docs` it is the article id/path.
- `char_limit_overide` — when `true`, raises the content cap from 8096 to 200000
  characters.
- `page` / `limit` — for `freecad-forum`, paginate the topic (`page`, default 1)
  and cap posts per page (`limit`, 1–100, default 20).

### `POST /web-search`

```json
{
  "query": "latest stable Node.js LTS version",
  "num_results": 10,
  "type": "auto",
  "include_domains": "nodejs.org",
  "exclude_domains": "",
  "include_text": false
}
```

- `query` — natural-language search query.
- `num_results` — 1–25, default 10.
- `type` — `auto` (default), `fast`, or `instant`.
- `include_domains` / `exclude_domains` — optional comma-separated domain lists
  (1–25 each) to restrict or filter sources.
- `include_text` — when `true`, includes a short text excerpt per result in
  addition to highlights.

Returns ranked results, each with `title`, `url`, optional `published_date` /
`author` / `score`, `highlights`, and optional `text`. Pass a `url` to
`/web-fetch` for the full page.

### `POST /web-fetch`

```json
{
  "url": "https://nodejs.org/en/about/previous-releases",
  "char_limit_overide": false,
  "highlights_query": "current LTS version"
}
```

- `url` — absolute `http`/`https` URL to read.
- `char_limit_overide` — when `true`, raises the content cap from 8096 to 200000
  characters.
- `highlights_query` — optional; surfaces the most relevant excerpts for that
  query in addition to the full text.

## Sources

- **parashell-docs** — searches the Parashell documentation. By default it
  works fully unauthenticated: it ranks the docs `llms.txt` index served at
  `HUBBLE_PARASHELL_DOCS_BASE` and reads full pages as raw markdown via the
  Mintlify `.md` suffix. No API key is required. If (and only if) both
  `HUBBLE_MINTLIFY_DOMAIN` and `HUBBLE_MINTLIFY_API_KEY` (a `mint_dsc_` assistant
  key) are set, it upgrades to the Mintlify Assistant Search API instead.
- **existing-freecad-docs** — searches the official FreeCAD wiki
  (`wiki.freecad.org`, MediaWiki) via a Camoufox stealth browser, with
  pagination, and returns cleaned page text.
- **freecad-forum** — drives a Camoufox stealth Firefox browser against
  `forum.freecad.org` search and topic pages, with pagination.

## Environment

| Variable                     | Required | Purpose                                                                           |
| ---------------------------- | -------- | --------------------------------------------------------------------------------- |
| `HUBBLE_MINTLIFY_DOMAIN`     | no       | Mintlify domain identifier for the Assistant Search API.                          |
| `HUBBLE_MINTLIFY_API_KEY`    | no       | Mintlify assistant key (`mint_dsc_`) enabling the search API.                     |
| `HUBBLE_PARASHELL_DOCS_BASE` | yes      | Docs base URL for parashell-docs (e.g. `https://docs.parashell.cloud`). Required. |
| `EXA_API_KEY`                | yes*     | Exa API key powering `/web-search` and `/web-fetch`. Required for those routes.   |
| `HUBBLE_EXA_BASE`            | no       | Overrides the Exa API base URL (default `https://api.exa.ai`).                    |
| `HUBBLE_CAMOUFOX_HEADLESS`   | no       | `virtual` (Xvfb), `true`, or `false`. Container default is `virtual`.             |
| `HUBBLE_CAMOUFOX_OS`         | no       | Spoofed OS (`windows`, `macos`, `linux`). Default rotates across all three.       |
| `HUBBLE_ALLOWED_USERS`       | no       | Comma-separated WorkOS user ids allowed to call. Empty means all authenticated.   |
| `WORKOS_JWKS_URL`            | no       | Overrides the derived JWKS URL.                                                   |
| `WORKOS_JWT_ISSUER`          | no       | Overrides the expected token issuer.                                              |
| `WORKOS_JWT_AUDIENCE`        | no       | Enables audience verification when set.                                           |
| `HOSTCONTROL_URL`            | no       | Overrides the HostControl document URL.                                           |

## Local Testing

```powershell
doppler run -- uv run uvicorn main:app --port 8090
```

The Camoufox browser must be fetched once locally with `python -m camoufox fetch`.
