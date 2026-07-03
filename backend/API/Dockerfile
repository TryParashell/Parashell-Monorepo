FROM litellm/litellm:main-latest

ENV USE_AIOHTTP_TRANSPORT="True"

COPY startup.py /app/startup.py
COPY langfuse_prompt_hook.py /app/langfuse_prompt_hook.py
COPY custom_auth.py /app/custom_auth.py
RUN pip install --no-cache-dir "PyJWT[crypto]>=2.8,<3"

EXPOSE 4000

ENTRYPOINT ["sh", "-c"]
CMD ["python /app/startup.py && litellm --config /app/generated_config.yaml --port 4000 --num_workers 4 --run_gunicorn --max_requests_before_restart 2000000"]