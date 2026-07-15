# CryptoControl (cryptocontrol.parashell.cloud) IN_DEVELOPMENT

## This acts as a source of truth for all crypto public keys, signatures and hashes that can be pulled by publically facing services and backend services


The **EXACT** URL is as follows:
```bash
https://cryptocontrol.parashell.cloud/a.json
```
This URL does NOT change, ever.

Other variations, for specialised purposes may include:
```bash
https://cryptocontrol.parashell.cloud/a.json
https://cryptocontrol.parashell.cloud/b.json
Through to z...
https://cryptocontrol.parashell.cloud/aa.json
https://cryptocontrol.parashell.cloud/ab.json
Through to zz...
https://cryptocontrol.parashell.cloud/aaa.json
https://cryptocontrol.parashell.cloud/aab.json
Through to zzz...

And so on...
```

## Schema validation

`src/a.json` declares `"$schema": "./schema.json"` so JSON Schema-aware editors and CI validators can enforce the cryptocontrol contract.

This is still normal JSON. Consumers that do not implement JSON Schema will treat `"$schema"` as an ordinary top-level key, and the existing runtime clients continue to enforce the numeric `"schema": 1` field.

Publish `src/schema.json` alongside `src/a.json` so remote validators can resolve the relative schema URL.
