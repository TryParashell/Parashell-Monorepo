import os
import sys

from openai import OpenAI
from openai import APIStatusError, APIConnectionError


def main() -> int:
    base_url = os.environ.get("PROXY_BASE_URL", "http://localhost:4000/v1")
    api_key = "sk-test"
    model = os.environ.get("TEST_MODEL", "google/gemini-3.5-flash")

    if not api_key:
        print("LITELLM_MASTER_KEY is not set. Export it before running this test.")
        return 2

    client = OpenAI(base_url=base_url, api_key=api_key)

    print(f"POST {base_url}/chat/completions  model={model}")
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a terse assistant."},
                {"role": "user", "content": "Reply with exactly the word: pong"},
            ],
            max_tokens=1600,
            temperature=0,
        )
    except APIConnectionError as error:
        print(f"Connection failed: could not reach proxy at {base_url}")
        print(f"Details: {error}")
        return 1
    except APIStatusError as error:
        print(f"Proxy returned HTTP {error.status_code}")
        print(error.response.text)
        return 1

    choice = response.choices[0]
    content = choice.message.content or ""

    print("--- response ---")
    print(f"id:            {response.id}")
    print(f"model:         {response.model}")
    print(f"finish_reason: {choice.finish_reason}")
    if response.usage is not None:
        print(
            "tokens:        "
            f"prompt={response.usage.prompt_tokens} "
            f"completion={response.usage.completion_tokens} "
            f"total={response.usage.total_tokens}"
        )
    print(f"content:       {content.strip()!r}")

    if not content.strip():
        print("FAIL: response content was empty")
        return 1

    print("PASS: received a non-empty chat completion")
    return 0


if __name__ == "__main__":
    sys.exit(main())
