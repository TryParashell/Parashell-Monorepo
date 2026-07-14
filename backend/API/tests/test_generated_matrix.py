from __future__ import annotations

import json
from urllib.error import URLError

import pytest

from test_startup import load_startup

MODEL_CASES = [
    (
        {
            "id": "anthropic/claude-sonnet-4",
            "name": "Claude Sonnet 4",
            "canonical_slug": "anthropic/claude-sonnet-4",
            "supported_parameters": ["tools", "reasoning", "verbosity"],
            "top_provider": {"max_completion_tokens": 64000},
            "pricing": {
                "prompt": "0.000003",
                "completion": "0.000015",
                "input_cache_read": "0.0000003",
                "input_cache_write": "0.00000375",
            },
            "context_length": 200000,
        },
        {
            "supports_reasoning": True,
            "reasoning_max_tokens_supported": True,
            "supports_verbosity": True,
            "has_prompt_price": True,
            "has_cache_write": True,
        },
    ),
]


@pytest.mark.parametrize("model,expected", MODEL_CASES)
def test_openrouter_model_conversion_preserves_merge_critical_metadata(
    monkeypatch, tmp_path, model, expected
):
    module, _, _ = load_startup(monkeypatch, tmp_path, [model])

    entry = module.model_list[0]
    info = entry["model_info"]
    params = entry["litellm_params"]

    assert entry["model_name"] == f"openrouter/{model['id']}"
    assert params["model"] == f"openrouter/{model['id']}"
    assert params["api_key"] == "os.environ/OPENROUTER_API_KEY"
    assert params["extra_headers"] == {"X-OpenRouter-Cache": "true"}
    assert params["extra_body"] == {"usage": {"include": True}}
    assert info["openrouter_id"] == model["id"]
    assert info["supports_reasoning"] is expected["supports_reasoning"]
    assert (
        info["reasoning_max_tokens_supported"]
        is expected["reasoning_max_tokens_supported"]
    )
    assert info["supports_verbosity"] is expected["supports_verbosity"]
    assert ("input_cost_per_token" in params) is expected["has_prompt_price"]
    assert ("cache_creation_input_token_cost" in params) is expected["has_cache_write"]


@pytest.mark.parametrize(
    "pricing",
    [
        {"prompt": "0", "completion": "0"},
        {"prompt": "unknown", "completion": "-1"},
    ],
)
def test_openrouter_models_without_positive_input_and_output_prices_are_rejected(
    monkeypatch, tmp_path, pricing
):
    with pytest.raises(SystemExit):
        load_startup(
            monkeypatch,
            tmp_path,
            [{"id": "provider/unpriced", "name": "Unpriced", "pricing": pricing}],
        )


@pytest.mark.parametrize(
    "bad_model_id",
    [
        "openrouter/auto",
        "openrouter/router",
        "anthropic/claude-sonnet~beta",
        "google/gemini~experimental",
        "~anonymous-alias",
    ],
)
def test_openrouter_alias_and_router_models_are_rejected_before_config_generation(
    monkeypatch, tmp_path, bad_model_id
):
    with pytest.raises(SystemExit):
        load_startup(monkeypatch, tmp_path, [{"id": bad_model_id, "name": "Alias"}])


@pytest.mark.parametrize(
    "pricing,expected_keys",
    [
        (
            {"prompt": "0.1", "completion": "0.2"},
            {"input_cost_per_token", "output_cost_per_token"},
        ),
        (
            {
                "prompt": "0.1",
                "completion": "0.2",
                "input_cache_read": "0.3",
                "input_cache_write": "0.4",
            },
            {
                "input_cost_per_token",
                "output_cost_per_token",
                "cache_read_input_token_cost",
                "cache_creation_input_token_cost",
            },
        ),
        (
            {
                "prompt": "0.1",
                "completion": "0.2",
                "input_cache_read": "-1",
                "input_cache_write": [],
            },
            {"input_cost_per_token", "output_cost_per_token"},
        ),
    ],
)
def test_openrouter_pricing_only_emits_valid_non_negative_costs(
    monkeypatch, tmp_path, pricing, expected_keys
):
    module, _, _ = load_startup(
        monkeypatch,
        tmp_path,
        [{"id": "provider/model", "name": "Model", "pricing": pricing}],
    )
    params = module.model_list[0]["litellm_params"]
    pricing_keys = {
        "input_cost_per_token",
        "output_cost_per_token",
        "cache_read_input_token_cost",
        "cache_creation_input_token_cost",
    }
    assert pricing_keys.intersection(params) == expected_keys


@pytest.mark.parametrize(
    "document_url",
    [
        "https://hostcontrol.parashell.cloud/a.json",
        "https://example.test/hostcontrol.json",
    ],
)
def test_hostcontrol_fetch_uses_required_headers_and_configurable_url(
    custom_auth, monkeypatch, document_url
):
    monkeypatch.setenv("HOSTCONTROL_URL", document_url)
    seen = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({"schema": 1, "services": {}}).encode()

    def fake_urlopen(request, timeout):
        seen["url"] = request.full_url
        seen["headers"] = dict(request.header_items())
        seen["timeout"] = timeout
        return Response()

    monkeypatch.setattr(custom_auth, "urlopen", fake_urlopen)

    assert custom_auth._hostcontrol_document()["schema"] == 1
    assert seen["url"] == document_url
    assert seen["timeout"] == 10
    assert seen["headers"]["Accept"] == "application/json"
    assert seen["headers"]["User-agent"] == "PS-API/0.1.0"
    assert seen["headers"]["X-parashell-d-id"] == "backend-api"


@pytest.mark.parametrize(
    "exc", [URLError("dns"), OSError("socket"), ValueError("bad json")]
)
def test_hostcontrol_fetch_failures_are_normalized(custom_auth, monkeypatch, exc):
    monkeypatch.setattr(
        custom_auth, "urlopen", lambda *args, **kwargs: (_ for _ in ()).throw(exc)
    )

    with pytest.raises(RuntimeError, match="HostControl is unavailable"):
        custom_auth._hostcontrol_document()


@pytest.mark.parametrize(
    "claims,expected_org",
    [
        (
            {
                "sub": "user_1",
                "org_id": "org_primary",
                "organization_id": "org_secondary",
            },
            "org_primary",
        ),
        ({"sub": "user_1", "organization_id": "org_secondary"}, "org_secondary"),
        ({"sub": "user_1"}, None),
    ],
)
def test_user_api_key_auth_org_claim_precedence_and_absence(
    custom_auth, monkeypatch, claims, expected_org
):
    monkeypatch.setattr(
        custom_auth, "_decode_workos_access_token", lambda token: claims
    )
    import asyncio

    result = asyncio.run(custom_auth.user_api_key_auth(None, "token"))

    assert result.org_id == expected_org
    assert result.team_id == expected_org
    assert ("workos_org_id" in result.metadata) is (expected_org is not None)


@pytest.mark.parametrize(
    "headers,expected",
    [
        (
            {"Host": "edge", "Connection": "close", "Authorization": "Bearer x"},
            {"Authorization": "Bearer x"},
        ),
        (
            {"Transfer-Encoding": "chunked", "Content-Length": "2", "X-Trace": "abc"},
            {"Content-Length": "2", "X-Trace": "abc"},
        ),
        (
            {"TE": "trailers", "TrailerS": "x", "Accept": "application/json"},
            {"Accept": "application/json"},
        ),
        (
            {"Upgrade": "websocket", "Keep-Alive": "timeout=5", "User-Agent": "client"},
            {"User-Agent": "client"},
        ),
    ],
)
def test_proxy_header_filter_blocks_hop_by_hop_headers_without_dropping_payload_headers(
    proxy, headers, expected
):
    assert proxy._filtered_headers(headers.items()) == expected
