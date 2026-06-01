import os
import sys

from openai import OpenAI
from openai import APIStatusError, APIConnectionError


def extract_reasoning(delta):
    if delta is None:
        return None
    for attr in ("reasoning_content", "reasoning"):
        value = getattr(delta, attr, None)
        if isinstance(value, str) and value:
            return value
    extra = getattr(delta, "model_extra", None)
    if isinstance(extra, dict):
        for key in ("reasoning_content", "reasoning"):
            value = extra.get(key)
            if isinstance(value, str) and value:
                return value
    return None


def reasoning_payload():
    effort = os.environ.get("REASONING_EFFORT", "high").strip().lower()
    if effort in ("none", "off", ""):
        return None
    if effort in ("low", "medium", "high"):
        return {"effort": effort}
    try:
        max_tokens = int(effort)
    except ValueError:
        return {"effort": "high"}
    if max_tokens <= 0:
        return None
    return {"max_tokens": max_tokens}


def main() -> int:
    base_url = os.environ.get("PROXY_BASE_URL", "http://localhost:4000/v1")
    api_key = os.environ.get("LITELLM_API_KEY", "sk-test")
    model = os.environ.get("TEST_MODEL", "openrouter/google/gemini-3.5-flash")
    prompt = os.environ.get("TEST_PROMPT", "Briefly, what is 17 * 23? Show your reasoning.")

    client = OpenAI(base_url=base_url, api_key=api_key)

    extra_body = {}
    reasoning = reasoning_payload()
    if reasoning is not None:
        extra_body["reasoning"] = reasoning

    print(f"POST {base_url}/chat/completions  model={model}  reasoning={reasoning}")
    try:
        stream = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a terse assistant."},
                {"role": "user", "content": prompt},
            ],
            max_tokens=1600,
            temperature=0,
            stream=True,
            stream_options={"include_usage": True},
            extra_body=extra_body,
        )
    except APIConnectionError as error:
        print(f"Connection failed: could not reach proxy at {base_url}")
        print(f"Details: {error}")
        return 1
    except APIStatusError as error:
        print(f"Proxy returned HTTP {error.status_code}")
        print(error.response.text)
        return 1

    reasoning_started = False
    content_started = False
    reasoning_text = []
    content_text = []
    finish_reason = None
    response_id = None
    response_model = None
    usage = None

    try:
        for chunk in stream:
            if response_id is None and getattr(chunk, "id", None):
                response_id = chunk.id
            if response_model is None and getattr(chunk, "model", None):
                response_model = chunk.model
            if getattr(chunk, "usage", None) is not None:
                usage = chunk.usage

            choices = getattr(chunk, "choices", None) or []
            if not choices:
                continue

            choice = choices[0]
            if getattr(choice, "finish_reason", None):
                finish_reason = choice.finish_reason

            delta = getattr(choice, "delta", None)

            reasoning_delta = extract_reasoning(delta)
            if reasoning_delta:
                if not reasoning_started:
                    print("--- reasoning ---")
                    reasoning_started = True
                reasoning_text.append(reasoning_delta)
                sys.stdout.write(reasoning_delta)
                sys.stdout.flush()

            content_delta = getattr(delta, "content", None) if delta is not None else None
            if content_delta:
                if not content_started:
                    if reasoning_started:
                        sys.stdout.write("\n")
                    print("--- content ---")
                    content_started = True
                content_text.append(content_delta)
                sys.stdout.write(content_delta)
                sys.stdout.flush()
    except APIStatusError as error:
        print(f"\nProxy returned HTTP {error.status_code}")
        print(error.response.text)
        return 1

    sys.stdout.write("\n")

    print("--- response ---")
    print(f"id:                 {response_id}")
    print(f"model:              {response_model}")
    print(f"finish_reason:      {finish_reason}")
    if usage is not None:
        print(
            "tokens:             "
            f"prompt={usage.prompt_tokens} "
            f"completion={usage.completion_tokens} "
            f"total={usage.total_tokens}"
        )
    print(f"reasoning_received: {bool(reasoning_text)}")

    joined_content = "".join(content_text).strip()
    if not joined_content:
        print("FAIL: response content was empty")
        return 1

    if reasoning is not None and not reasoning_text:
        print("NOTE: reasoning was requested but the model returned none (unsupported or excluded)")

    print("PASS: received a non-empty chat completion")
    return 0


if __name__ == "__main__":
    sys.exit(main())
