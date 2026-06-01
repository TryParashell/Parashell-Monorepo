import os
import sys

import requests
from openai import OpenAI
from openai import APIStatusError, APIConnectionError


def proxy_root(base_url: str) -> str:
    return base_url[:-3] if base_url.rstrip("/").endswith("/v1") else base_url.rstrip("/")


def get_model_info(base_url: str, api_key: str) -> dict:
    url = f"{proxy_root(base_url)}/model/info"
    r = requests.get(url, headers={"Authorization": f"Bearer {api_key}"}, timeout=30)

    if r.status_code >= 400:
        print(f"GET {url}")
        print(f"Model info returned HTTP {r.status_code}")
        print(r.text)
        return {}

    payload = r.json()
    rows = payload.get("data", [])

    return {
        row.get("model_name"): row
        for row in rows
        if row.get("model_name")
    }


def main() -> int:
    base_url = os.environ.get("PROXY_BASE_URL", "http://localhost:4000/v1")
    api_key = os.environ.get("LITELLM_API_KEY", "sk-test")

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

    info_by_model = get_model_info(base_url, api_key)
    model_ids = sorted(model.id for model in models.data)

    print("--- models ---")
    for model_id in model_ids:
        row = info_by_model.get(model_id, {})
        info = row.get("model_info") or {}

        friendly_name = (
            info.get("friendly_name")
            or info.get("display_name")
            or info.get("name")
            or "-"
        )

        supports_reasoning = info.get("supports_reasoning")
        reasoning_effort_levels = info.get("reasoning_effort_levels") or []
        supports_verbosity = info.get("supports_verbosity")
        context_length = info.get("context_length") or info.get("max_input_tokens")
        max_output_tokens = info.get("max_output_tokens")
        input_cost_per_token = info.get("input_cost_per_token")
        output_cost_per_token = info.get("output_cost_per_token")

        def per_million(value):
            if value is None:
                return "-"
            return f"${float(value) * 1_000_000:.2f}/1M"

        print(model_id)
        print(f"  name: {friendly_name}")
        print(f"  reasoning: {supports_reasoning}")
        print(f"  reasoning_effort: {', '.join(reasoning_effort_levels) if reasoning_effort_levels else '-'}")
        print(f"  verbosity: {supports_verbosity}")
        print(f"  context: {context_length}")
        print(f"  max_output: {max_output_tokens}")
        print(f"  input_price: {per_million(input_cost_per_token)}")
        print(f"  output_price: {per_million(output_cost_per_token)}")

    print(f"count: {len(model_ids)}")

    if not model_ids:
        print("FAIL: proxy returned no models")
        return 1

    print("PASS: received a non-empty model list")
    return 0


if __name__ == "__main__":
    sys.exit(main())