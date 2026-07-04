import os
import yaml

REASONING_EFFORT_LEVELS = ("minimal", "low", "medium", "high", "xhigh", "max")

if not os.environ.get("OPENROUTER_API_KEY"):
    print("OPENROUTER_API_KEY environment variable is not set", flush=True)
    raise SystemExit(1)

model_list = [
    {
        "model_name": "openrouter/*",
        "litellm_params": {
            "model": "openrouter/*",
            "api_base": "https://openrouter.ai/api/v1",
            "api_key": "os.environ/OPENROUTER_API_KEY",
            "extra_headers": {"X-OpenRouter-Cache": "true"}
        },
        "model_info": {
            "display_name": "OpenRouter",
            "friendly_name": "OpenRouter",
            "openrouter_id": "*",
            "supports_reasoning": True,
            "reasoning_effort_supported": True,
            "reasoning_effort_levels": list(REASONING_EFFORT_LEVELS),
            "reasoning_max_tokens_supported": True,
            "reasoning_can_disable": True,
            "supports_verbosity": True,
            "supported_parameters": [
                "reasoning",
                "reasoning_effort",
                "verbosity"
            ],
        },
    }
]

config = {
    "model_list": model_list,
    "general_settings": {
        "master_key": "os.environ/LITELLM_MASTER_KEY",
        "custom_auth": "custom_auth.user_api_key_auth"
    },
    "litellm_settings": {
        "request_timeout": 600,
        "set_verbose": False,
        "json_logs": True,
        "drop_params": True,
        "num_retries": 2,
        "success_callback": ["langfuse_otel", "langfuse"],
        "failure_callback": ["langfuse_otel", "langfuse"],
        "callbacks": [
            "langfuse_prompt_hook.langfuse_prompt_hook_instance"
        ]
    },
    "router_settings": {
        "routing_strategy": "simple-shuffle"
    }
}


try:
    with open("/app/generated_config.yaml", "w") as f:
        yaml.dump(config, f)
except OSError as exc:
    print(f"Failed to write config: {exc.strerror}", flush=True)
    raise SystemExit(1)

print("Generated config with OpenRouter wildcard routing", flush=True)
