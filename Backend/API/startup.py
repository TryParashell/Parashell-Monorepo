import requests
import os
import yaml

def fetch_openrouter_models():
    r = requests.get(
        "https://openrouter.ai/api/v1/auth/key",
        headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"}
    )
    r.raise_for_status()
    key_data = r.json()
    allowed_models = key_data.get("data", {}).get("allowed_models", [])

    if not allowed_models:
        r2 = requests.get(
            "https://openrouter.ai/api/v1/models",
            headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"}
        )
        r2.raise_for_status()
        allowed_models = [m["id"] for m in r2.json()["data"]]

    model_list = []
    for model_id in allowed_models:
        model_list.append({
            "model_name": f"openrouter/{model_id}",
            "litellm_params": {
                "model": f"openrouter/{model_id}",
                "api_base": "https://openrouter.ai/api/v1",
                "api_key": "os.environ/OPENROUTER_API_KEY",
                "extra_headers": {"X-OpenRouter-Cache": "true"}
            }
        })
    return model_list

config = {
    "model_list": fetch_openrouter_models(),
    "general_settings": {
        "master_key": "os.environ/LITELLM_MASTER_KEY"
    },
    "litellm_settings": {
        "request_timeout": 600,
        "set_verbose": False,
        "json_logs": True,
        "drop_params": True,
        "num_retries": 2
    },
    "router_settings": {
        "routing_strategy": "simple-shuffle"
    }
}

with open("/app/generated_config.yaml", "w") as f:
    yaml.dump(config, f)

print(f"Generated config with {len(config['model_list'])} models")