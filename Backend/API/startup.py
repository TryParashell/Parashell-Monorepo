import requests
import os
import yaml

REASONING_EFFORT_LEVELS = ("minimal", "low", "medium", "high", "xhigh")

def derive_reasoning_capabilities(supported_parameters):
    params = set(supported_parameters or [])
    accepts_reasoning = "reasoning" in params
    accepts_effort = "reasoning_effort" in params or accepts_reasoning
    supported = accepts_reasoning or "reasoning_effort" in params

    return {
        "supported": supported,
        "effort_supported": supported and accepts_effort,
        "max_tokens_supported": supported and accepts_reasoning,
        "can_disable": supported,
        "verbosity_supported": "verbosity" in params,
        "effort_levels": list(REASONING_EFFORT_LEVELS) if (supported and accepts_effort) else [],
    }

def parse_price(value):
    if value is None:
        return None
    try:
        price = float(value)
    except (TypeError, ValueError):
        return None
    if price < 0:
        return None
    return price

def fetch_openrouter_models():
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY environment variable is not set")
    r = requests.get(
        "https://openrouter.ai/api/v1/models/user",
        headers={"Authorization": f"Bearer {api_key}"}
    )
    r.raise_for_status()

    allowed_models = [
        m
        for m in r.json()["data"]
        if "~" not in m["id"]
        and not m["id"].startswith("openrouter/")
    ]

    if not allowed_models:
        raise RuntimeError("No concrete OpenRouter models left after stripping aliases and routers")

    model_list = []
    for model in allowed_models:
        model_id = model["id"]
        supported_parameters = model.get("supported_parameters") or []
        reasoning_capabilities = derive_reasoning_capabilities(supported_parameters)
        top_provider = model.get("top_provider") or {}
        pricing = model.get("pricing") or {}

        input_cost_per_token = parse_price(pricing.get("prompt"))
        output_cost_per_token = parse_price(pricing.get("completion"))
        cache_read_cost_per_token = parse_price(pricing.get("input_cache_read"))
        cache_creation_cost_per_token = parse_price(pricing.get("input_cache_write"))

        litellm_params = {
            "model": f"openrouter/{model_id}",
            "api_base": "https://openrouter.ai/api/v1",
            "api_key": "os.environ/OPENROUTER_API_KEY",
            "extra_headers": {"X-OpenRouter-Cache": "true"}
        }

        if input_cost_per_token is not None:
            litellm_params["input_cost_per_token"] = input_cost_per_token
        if output_cost_per_token is not None:
            litellm_params["output_cost_per_token"] = output_cost_per_token
        if cache_read_cost_per_token is not None:
            litellm_params["cache_read_input_token_cost"] = cache_read_cost_per_token
        if cache_creation_cost_per_token is not None:
            litellm_params["cache_creation_input_token_cost"] = cache_creation_cost_per_token

        model_info = {
            "display_name": model.get("name"),
            "friendly_name": model.get("name"),
            "openrouter_id": model_id,
            "canonical_slug": model.get("canonical_slug"),
            "supports_reasoning": reasoning_capabilities["supported"],
            "reasoning_effort_supported": reasoning_capabilities["effort_supported"],
            "reasoning_effort_levels": reasoning_capabilities["effort_levels"],
            "reasoning_max_tokens_supported": reasoning_capabilities["max_tokens_supported"],
            "reasoning_can_disable": reasoning_capabilities["can_disable"],
            "supports_verbosity": reasoning_capabilities["verbosity_supported"],
            "supported_parameters": supported_parameters,
            "context_length": model.get("context_length"),
            "max_input_tokens": model.get("context_length"),
            "max_output_tokens": top_provider.get("max_completion_tokens"),
            "input_cost_per_token": input_cost_per_token,
            "output_cost_per_token": output_cost_per_token,
            "cache_read_input_token_cost": cache_read_cost_per_token,
            "cache_creation_input_token_cost": cache_creation_cost_per_token
        }

        model_list.append({
            "model_name": f"openrouter/{model_id}",
            "litellm_params": litellm_params,
            "model_info": model_info
        })

    langfuse_public_key = os.environ.get("LANGFUSE_PUBLIC_KEY", "")
    langfuse_secret_key = os.environ.get("LANGFUSE_SECRET_KEY", "")
    langfuse_prompt_name = os.environ.get("LANGFUSE_PROMPT_NAME", "")

    if langfuse_public_key and langfuse_secret_key and langfuse_prompt_name:
        print(f"Langfuse prompt management enabled: prompt={langfuse_prompt_name}", flush=True)

    return model_list
try:
    model_list = fetch_openrouter_models()
except requests.exceptions.HTTPError as exc:
    status = exc.response.status_code if exc.response is not None else "unknown"
    print(f"Failed to fetch models from OpenRouter: HTTP {status}", flush=True)
    raise SystemExit(1)
except requests.exceptions.ConnectionError:
    print("Failed to fetch models from OpenRouter: connection error", flush=True)
    raise SystemExit(1)
except requests.exceptions.Timeout:
    print("Failed to fetch models from OpenRouter: request timed out", flush=True)
    raise SystemExit(1)
except (KeyError, ValueError, RuntimeError) as exc:
    print(f"Failed to process OpenRouter model list: {exc}", flush=True)
    raise SystemExit(1)

langfuse_public_key = os.environ.get("LANGFUSE_PUBLIC_KEY", "")
langfuse_secret_key = os.environ.get("LANGFUSE_SECRET_KEY", "")
langfuse_prompt_name = os.environ.get("LANGFUSE_PROMPT_NAME", "")

config = {
    "model_list": model_list,
    "general_settings": {
        "master_key": "os.environ/LITELLM_MASTER_KEY"
    },
    "litellm_settings": {
        "request_timeout": 600,
        "set_verbose": False,
        "json_logs": True,
        "drop_params": True,
        "num_retries": 2,
        "success_callback": ["langfuse_otel", "langfuse"],
        "failure_callback": ["langfuse_otel", "langfuse"]
    },
    "router_settings": {
        "routing_strategy": "simple-shuffle"
    }
}

if langfuse_public_key and langfuse_secret_key and langfuse_prompt_name:
    config["prompts"] = [
        {
            "prompt_id": langfuse_prompt_name,
            "litellm_params": {
                "prompt_id": langfuse_prompt_name,
                "prompt_integration": "langfuse",
                "langfuse_public_key": "os.environ/LANGFUSE_PUBLIC_KEY",
                "langfuse_secret_key": "os.environ/LANGFUSE_SECRET_KEY"
            }
        }
    ]
    print(f"Langfuse prompt management enabled: prompt={langfuse_prompt_name}", flush=True)

try:
    with open("/app/generated_config.yaml", "w") as f:
        yaml.dump(config, f)
except OSError as exc:
    print(f"Failed to write config: {exc.strerror}", flush=True)
    raise SystemExit(1)

print(f"Generated config with {len(config['model_list'])} models", flush=True)