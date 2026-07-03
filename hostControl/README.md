# HostControl (hostcontrol.parashell.cloud)

## This acts as a source of truth for all API domains when loaded via all of the user facing services


The **EXACT** URL is as follows:
```bash
https://hostcontrol.parashell.cloud/a.json
```
This URL does NOT change, ever.

Other variations, for specialised purposes may include:
```bash
https://hostcontrol.parashell.cloud/a.json
https://hostcontrol.parashell.cloud/b.json
Through to z...
https://hostcontrol.parashell.cloud/aa.json
https://hostcontrol.parashell.cloud/ab.json
Through to zz...
https://hostcontrol.parashell.cloud/aaa.json
https://hostcontrol.parashell.cloud/aab.json
Through to zzz...

And so on...
```

## Schema validation

`src/a.json` declares `"$schema": "./schema.json"` so JSON Schema-aware editors and CI validators can enforce the HostControl contract.

This is still normal JSON. Consumers that do not implement JSON Schema will treat `"$schema"` as an ordinary top-level key, and the existing runtime clients continue to enforce the numeric `"schema": 1` field.

Publish `src/schema.json` alongside `src/a.json` so remote validators can resolve the relative schema URL.
