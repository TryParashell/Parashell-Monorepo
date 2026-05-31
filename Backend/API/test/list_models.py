import os
import sys

from openai import OpenAI
from openai import APIStatusError, APIConnectionError


def main() -> int:
    base_url = os.environ.get("PROXY_BASE_URL", "http://localhost:4000/v1")
    api_key = "sk-test"

    client = OpenAI(base_url=base_url, api_key=api_key)

    print(f"GET {base_url}/models")
    try:
        models = client.models.list()
    except APIConnectionError as error:
        print(f"Connection failed: could not reach proxy at {base_url}")
        print(f"Details: {error}")
        return 1
    except APIStatusError as error:
        print(f"Proxy returned HTTP {error.status_code}")
        print(error.response.text)
        return 1

    model_ids = sorted(model.id for model in models.data)

    print("--- models ---")
    for model_id in model_ids:
        print(model_id)
    print(f"count: {len(model_ids)}")

    if not model_ids:
        print("FAIL: proxy returned no models")
        return 1

    print("PASS: received a non-empty model list")
    return 0


if __name__ == "__main__":
    sys.exit(main())
