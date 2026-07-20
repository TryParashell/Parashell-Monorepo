FROM ghcr.io/astral-sh/uv:0.11.7 AS uvbin
FROM python:3.12-slim-bookworm AS fetch

ENV XDG_CACHE_HOME=/opt/camoufox-cache \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app
COPY --from=uvbin /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

RUN python -m camoufox fetch \
    && python -c "from camoufox.pkgman import camoufox_path; print('camoufox baked at', camoufox_path(download_if_missing=False))"

COPY bake_split.py /tmp/bake_split.py
RUN python /tmp/bake_split.py /opt/camoufox-cache/camoufox /buckets 10


FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    XDG_CACHE_HOME=/opt/camoufox-cache \
    HUBBLE_CAMOUFOX_HEADLESS=virtual \
    PATH="/app/.venv/bin:$PATH" \
    PORT=8080

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends xvfb \
    && rm -rf /var/lib/apt/lists/*

COPY --from=uvbin /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project \
    && rm /usr/local/bin/uv
RUN python -m playwright install-deps firefox

COPY --from=fetch /buckets/0/ /opt/camoufox-cache/camoufox/
COPY --from=fetch /buckets/1/ /opt/camoufox-cache/camoufox/
COPY --from=fetch /buckets/2/ /opt/camoufox-cache/camoufox/
COPY --from=fetch /buckets/3/ /opt/camoufox-cache/camoufox/
COPY --from=fetch /buckets/4/ /opt/camoufox-cache/camoufox/
COPY --from=fetch /buckets/5/ /opt/camoufox-cache/camoufox/
COPY --from=fetch /buckets/6/ /opt/camoufox-cache/camoufox/
COPY --from=fetch /buckets/7/ /opt/camoufox-cache/camoufox/
COPY --from=fetch /buckets/8/ /opt/camoufox-cache/camoufox/
COPY --from=fetch /buckets/9/ /opt/camoufox-cache/camoufox/

RUN python -c "from camoufox.pkgman import camoufox_path; print('camoufox present at', camoufox_path(download_if_missing=False))"

COPY core.py main.py browser.py forum.py wiki.py docs.py web.py favicon.py rate_limit.py ./
COPY favicon.ico favicon.png favicon.svg ./

RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 8080

CMD ["sh", "-c", "/app/.venv/bin/uvicorn main:app --host 0.0.0.0 --port ${PORT}"]
