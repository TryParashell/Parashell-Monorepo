# Local Testing:

```powershell
docker build -t ps-completionsapi:latest .
doppler secrets download --no-file --format docker > .env.local
docker run --rm -p 4000:4000 --env-file docker.env ps-completionsapi:latest
del docker.env
```
