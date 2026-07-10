FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    XDG_CACHE_HOME=/opt/camoufox-cache

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends xvfb \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && python -m playwright install-deps firefox

RUN python -m camoufox fetch \
    && python -c "from camoufox.pkgman import camoufox_path; print('camoufox baked at', camoufox_path(download_if_missing=False))" \
    && chmod -R a+rX "$XDG_CACHE_HOME"

COPY core.py main.py browser.py forum.py wiki.py docs.py ./

RUN useradd --create-home --uid 10001 appuser
USER appuser

ENV HUBBLE_CAMOUFOX_HEADLESS=virtual \
    PORT=8080

EXPOSE 8080

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT}"]
