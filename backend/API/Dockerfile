FROM ghcr.io/astral-sh/uv:0.11.7 AS uvbin
FROM litellm/litellm:main-latest

ENV USE_AIOHTTP_TRANSPORT="True"

COPY pyproject.toml uv.lock /app/
COPY --from=uvbin /uv /usr/local/bin/uv
RUN cd /app \
    && uv sync --frozen --no-dev --no-install-project --inexact \
    && rm /usr/local/bin/uv

COPY startup.py /app/startup.py
COPY bootstrap_proxy.py /app/bootstrap_proxy.py
COPY error_sanitizer.py /app/error_sanitizer.py
COPY langfuse_prompt_hook.py /app/langfuse_prompt_hook.py
COPY custom_auth.py /app/custom_auth.py
COPY billing_gate.py /app/billing_gate.py
COPY billing_client.py /app/billing_client.py
COPY billing_math.py /app/billing_math.py
COPY openrouter_usage.py /app/openrouter_usage.py
COPY favicon_routes.py /app/favicon_routes.py
COPY favicon.ico favicon.png favicon.svg /app/

EXPOSE 4000

ENTRYPOINT ["sh", "-c"]
CMD ["/app/.venv/bin/python /app/startup.py && /app/.venv/bin/litellm --config /app/generated_config.yaml --port 4000 --num_workers 4 --run_gunicorn --max_requests_before_restart 2000000"]
