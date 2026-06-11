FROM ghcr.io/berriai/litellm:main-latest

ENV LITELLM_MODE="PRODUCTION"
ENV LITELLM_LOG="ERROR"
ENV USE_AIOHTTP_TRANSPORT="True"
ENV MAX_REQUESTS_BEFORE_RESTART="2000000"
ENV OR_SITE_URL="https://www.parashell.cloud"
ENV OR_APP_NAME="Parashell"
ENV OR_APP_CATEGORIES=""
ENV LANGFUSE_PUBLIC_KEY=""
ENV LANGFUSE_SECRET_KEY=""
ENV LANGFUSE_HOST="https://us.cloud.langfuse.com"
ENV LANGFUSE_OTEL_HOST="https://us.cloud.langfuse.com"
ENV EPHEMERAL_URL=""
ENV EPHEMERAL_OFFLOAD_MIN_CHARS="100"
ENV EPHEMERAL_TIMEOUT_SECONDS="30"

COPY startup.py /app/startup.py
COPY langfuse_prompt_hook.py /app/langfuse_prompt_hook.py
COPY ephemeral_offload_hook.py /app/ephemeral_offload_hook.py

EXPOSE 4000

ENTRYPOINT ["sh", "-c"]
CMD ["python /app/startup.py && litellm --config /app/generated_config.yaml --port 4000 --num_workers 4 --run_gunicorn --max_requests_before_restart 2000000"]