FROM ghcr.io/astral-sh/uv:0.11.7 AS uvbin
FROM litellm/litellm:main-latest

ENV USE_AIOHTTP_TRANSPORT="True"

COPY startup.py /app/startup.py
COPY langfuse_prompt_hook.py /app/langfuse_prompt_hook.py
COPY custom_auth.py /app/custom_auth.py
COPY favicon_routes.py /app/favicon_routes.py
COPY favicon.ico favicon.png favicon.svg /app/
COPY --from=uvbin /uv /usr/local/bin/uv
RUN uv pip install --python /app/.venv/bin/python --no-cache "PyJWT[crypto]==2.13.0" \
    && rm /usr/local/bin/uv

EXPOSE 4000

ENTRYPOINT ["sh", "-c"]
CMD ["python /app/startup.py && litellm --config /app/generated_config.yaml --port 4000 --num_workers 4 --run_gunicorn --max_requests_before_restart 2000000"]
