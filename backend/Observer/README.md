# Observer

Takes a large tool output plus a `lookingFor` field and returns compact Markdown,
either an excerpt scoped to `lookingFor` or a summary of the whole output.

Request envelope (`POST /`):

```json
{ "c": "<base64 tool output>", "l": "<lookingFor>" }
```

Response envelope:

```json
{ "md": "<markdown>" }
```

`c` decodes to at most 128KB of tool output; anything above (128KB - 3 bytes) is
truncated with an appended ellipsis. `l` is hard-validated: 3-50 lowercase words,
no punctuation, an asterisk wildcard allowed. `md` aims for 2048 characters or
fewer and is truncated to 3069 characters with an appended ellipsis.

# Local Testing:

```powershell
doppler run -- uv run uvicorn main:app
```
