FROM ghcr.io/astral-sh/uv:0.11.7 AS uvbin
FROM litellm/litellm:main-latest

ENV USE_AIOHTTP_TRANSPORT="True"

COPY pyproject.toml uv.lock /app/
COPY --from=uvbin /uv /usr/local/bin/uv
RUN cd /app \
    && uv sync --frozen --no-dev --no-install-project --inexact \
    && rm /usr/local/bin/uv

COPY *.py /app/
COPY favicon.ico favicon.png favicon.svg /app/

EXPOSE 4000

ENTRYPOINT ["sh", "-c"]
CMD ["/app/.venv/bin/python /app/startup.py && /app/.venv/bin/litellm --config /app/generated_config.yaml --port 4000 --num_workers 4 --run_gunicorn --max_requests_before_restart 2000000"]
