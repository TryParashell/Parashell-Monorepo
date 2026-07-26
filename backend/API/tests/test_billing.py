import asyncio
import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import billing_client
import billing_gate
import billing_math
import openrouter_usage
from billing_math import ModelPrices


def test_estimate_input_tokens_counts_string_and_parts():
    data = {
        "messages": [
            {"role": "user", "content": "a" * 40},
            {"role": "user", "content": [{"type": "text", "text": "b" * 8}]},
        ]
    }
    assert billing_math.estimate_input_tokens(data) == 12


def test_plan_request_budget_caps_output_tokens():
    prices = ModelPrices(input=0.0, output=0.001)
    budget = billing_math.plan_request_budget(1.0, 0, prices)
    assert budget.can_afford is True
    assert budget.max_output_tokens == 949


def test_plan_request_budget_rejects_when_balance_too_low():
    prices = ModelPrices(input=0.0, output=0.001)
    budget = billing_math.plan_request_budget(0.01, 0, prices)
    assert budget.can_afford is False
    assert budget.max_output_tokens is None


def test_plan_request_budget_rejects_when_input_exceeds_balance():
    prices = ModelPrices(input=0.001, output=0.001)
    budget = billing_math.plan_request_budget(0.005, 100, prices)
    assert budget.can_afford is False


def test_plan_request_budget_uncapped_without_output_price():
    prices = ModelPrices(input=0.0, output=0.0)
    budget = billing_math.plan_request_budget(0.0001, 10, prices)
    assert budget.can_afford is True
    assert budget.max_output_tokens is None


def test_load_price_map(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text(
        "model_list:\n"
        "  - model_name: openrouter/x\n"
        "    litellm_params:\n"
        "      input_cost_per_token: 0.000002\n"
        "      output_cost_per_token: 0.000008\n",
        encoding="utf-8",
    )
    prices = billing_math.load_price_map(str(config))
    assert prices["openrouter/x"].input == 0.000002
    assert prices["openrouter/x"].output == 0.000008


def test_running_cost():
    assert billing_math.running_cost(0.1, 40, 0.001) == pytest.approx(0.11)


def test_usage_cost_bills_cached_tokens_at_cache_read():
    prices = ModelPrices(input=0.00001, output=0.00003, cache_read=0.000001)
    cost = billing_math.usage_cost(prices, 1000, 100, 900)
    expected = 100 * 0.00001 + 900 * 0.000001 + 100 * 0.00003
    assert cost == pytest.approx(expected)


def test_usage_cost_falls_back_to_input_without_cache_price():
    prices = ModelPrices(input=0.00001, output=0.00003)
    cost = billing_math.usage_cost(prices, 1000, 100, 900)
    expected = 1000 * 0.00001 + 100 * 0.00003
    assert cost == pytest.approx(expected)


def test_usage_cost_clamps_cached_to_prompt():
    prices = ModelPrices(input=0.00001, output=0.0, cache_read=0.0)
    cost = billing_math.usage_cost(prices, 500, 0, 9000)
    assert cost == pytest.approx(0.0)


def test_usage_cost_returns_none_when_unpriced():
    assert billing_math.usage_cost(ModelPrices(input=0.001, output=None), 10, 5) is None


def test_clamp_output_tokens_caps_to_model_max_output():
    limits = billing_math.ModelLimits(max_output_tokens=32000, context_length=1_050_000)
    assert billing_math.clamp_output_tokens(1_189_460, limits, 1572) == 32000


def test_clamp_output_tokens_caps_to_context_room_when_no_output_limit():
    limits = billing_math.ModelLimits(max_output_tokens=None, context_length=1_050_000)
    assert billing_math.clamp_output_tokens(1_189_460, limits, 50_000) == 1_000_000


def test_clamp_output_tokens_returns_affordable_without_limits():
    assert billing_math.clamp_output_tokens(500, None, 10) == 500
    limits = billing_math.ModelLimits(max_output_tokens=None, context_length=None)
    assert billing_math.clamp_output_tokens(500, limits, 10) == 500


def test_clamp_output_tokens_ignores_nonpositive_context_room():
    limits = billing_math.ModelLimits(max_output_tokens=None, context_length=1000)
    assert billing_math.clamp_output_tokens(500, limits, 2000) == 500


def test_load_limits_map_reads_model_info(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text(
        "model_list:\n"
        "  - model_name: openrouter/x\n"
        "    litellm_params:\n"
        "      input_cost_per_token: 0.00001\n"
        "      output_cost_per_token: 0.00003\n"
        "    model_info:\n"
        "      max_output_tokens: 32000\n"
        "      context_length: 1050000\n",
        encoding="utf-8",
    )
    limits = billing_math.load_limits_map(str(config))
    assert limits["openrouter/x"].max_output_tokens == 32000
    assert limits["openrouter/x"].context_length == 1050000


def test_pre_call_hook_clamps_cap_to_model_limits(monkeypatch):
    _patch_authorize(
        monkeypatch,
        {"allowed": True, "balanceUsd": 1000.0, "creditMarkup": 1.0},
    )
    monkeypatch.setattr(
        billing_gate,
        "_price_map",
        lambda: {"openrouter/x": ModelPrices(input=0.0, output=0.00003)},
    )
    monkeypatch.setattr(
        billing_gate,
        "_limits_map",
        lambda: {
            "openrouter/x": billing_math.ModelLimits(
                max_output_tokens=32000, context_length=1_050_000
            )
        },
    )
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id="user_1")
    data = {"model": "openrouter/x", "messages": [{"role": "user", "content": "hi"}]}

    result = asyncio.run(gate.async_pre_call_hook(key, None, data, "acompletion"))
    assert result["max_tokens"] == 32000


def test_load_price_map_reads_cache_read_cost(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text(
        "model_list:\n"
        "  - model_name: openrouter/x\n"
        "    litellm_params:\n"
        "      input_cost_per_token: 0.00001\n"
        "      output_cost_per_token: 0.00003\n"
        "      cache_read_input_token_cost: 0.000001\n",
        encoding="utf-8",
    )
    prices = billing_math.load_price_map(str(config))
    assert prices["openrouter/x"].cache_read == 0.000001


def test_raw_budget_applies_markup():
    assert billing_math.raw_budget_usd(1.0, 1.25) == pytest.approx(0.8)
    assert billing_math.raw_budget_usd(1.0, 0) == 1.0
    assert billing_math.raw_budget_usd(1.0, 1.0) == 1.0


def test_plan_request_budget_markup_reduces_cap():
    prices = ModelPrices(input=0.0, output=0.001)
    no_markup = billing_math.plan_request_budget(1.0, 0, prices, 1.0)
    with_markup = billing_math.plan_request_budget(1.0, 0, prices, 1.25)
    assert with_markup.can_afford is True
    assert with_markup.max_output_tokens < no_markup.max_output_tokens


class _FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload
        self.text = "" if payload is None else json.dumps(payload)

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


class _FakeAsyncClient:
    status_code = 200
    payload = {}
    last_request = None

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, url, headers=None, json=None):
        _FakeAsyncClient.last_request = {"url": url, "headers": headers, "json": json}
        return _FakeResponse(_FakeAsyncClient.status_code, _FakeAsyncClient.payload)


def _configure_billing(monkeypatch):
    monkeypatch.setenv("INTERNAL_BILLING_SECRET", "top-secret")
    monkeypatch.setenv("ACCOUNT_DASHBOARD_URL", "http://localhost:3000")
    billing_client._dashboard_base_url.cache_clear()
    monkeypatch.setattr(billing_client.httpx, "AsyncClient", _FakeAsyncClient)


def test_authorize_forwards_secret_and_returns_decision(monkeypatch):
    _configure_billing(monkeypatch)
    _FakeAsyncClient.status_code = 200
    _FakeAsyncClient.payload = {"allowed": True, "balanceUsd": 5.0}

    result = asyncio.run(billing_client.authorize("user_1"))

    assert result == {"allowed": True, "balanceUsd": 5.0}
    assert (
        _FakeAsyncClient.last_request["headers"]["X-Internal-Billing-Secret"]
        == "top-secret"
    )
    assert _FakeAsyncClient.last_request["json"] == {"userId": "user_1"}


def test_authorize_fails_open_without_secret(monkeypatch):
    monkeypatch.delenv("INTERNAL_BILLING_SECRET", raising=False)
    monkeypatch.setenv("ACCOUNT_DASHBOARD_URL", "http://localhost:3000")
    billing_client._dashboard_base_url.cache_clear()
    assert asyncio.run(billing_client.authorize("user_1")) is None


def test_report_usage_skips_non_positive(monkeypatch):
    _configure_billing(monkeypatch)
    assert asyncio.run(billing_client.report_usage("user_1", 0.0, "k")) is False


def test_report_usage_success(monkeypatch):
    _configure_billing(monkeypatch)
    _FakeAsyncClient.status_code = 200
    _FakeAsyncClient.payload = {"reported": True}
    ok = asyncio.run(billing_client.report_usage("user_1", 0.25, "usage_abc"))
    assert ok is True
    assert _FakeAsyncClient.last_request["json"] == {
        "userId": "user_1",
        "amountUsd": 0.25,
        "idempotencyKey": "usage_abc",
    }


def _patch_authorize(monkeypatch, decision):
    async def fake_authorize(user_id):
        return decision

    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "authorize", fake_authorize)


def test_pre_call_hook_raises_402_when_not_allowed(monkeypatch):
    _patch_authorize(monkeypatch, {"allowed": False})
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id="user_1")

    with pytest.raises(HTTPException) as excinfo:
        asyncio.run(
            gate.async_pre_call_hook(
                key, None, {"model": "openrouter/x", "messages": []}, "acompletion"
            )
        )
    assert excinfo.value.status_code == 402
    assert excinfo.value.detail["error"]["code"] == "insufficient_credits"


def test_pre_call_hook_caps_max_tokens_when_overages_off(monkeypatch):
    _patch_authorize(
        monkeypatch,
        {"allowed": True, "overagesEnabled": False, "balanceUsd": 1.0},
    )
    monkeypatch.setattr(
        billing_gate,
        "_price_map",
        lambda: {"openrouter/x": ModelPrices(input=0.0, output=0.001)},
    )
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id="user_1")
    data = {"model": "openrouter/x", "messages": [{"role": "user", "content": "hi"}]}

    result = asyncio.run(gate.async_pre_call_hook(key, None, data, "acompletion"))

    assert result["max_tokens"] == 949


def test_pre_call_hook_applies_credit_markup(monkeypatch):
    _patch_authorize(
        monkeypatch,
        {
            "allowed": True,
            "overagesEnabled": False,
            "balanceUsd": 1.0,
            "creditMarkup": 1.25,
        },
    )
    prices = ModelPrices(input=0.0, output=0.001)
    monkeypatch.setattr(billing_gate, "_price_map", lambda: {"openrouter/x": prices})
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id="user_1")
    data = {"model": "openrouter/x", "messages": []}

    result = asyncio.run(gate.async_pre_call_hook(key, None, data, "acompletion"))

    expected = billing_math.plan_request_budget(1.0, 0, prices, 1.25).max_output_tokens
    assert result["max_tokens"] == expected
    assert result["ps_billing"]["raw_budget_usd"] == pytest.approx(0.8)


def test_pre_call_hook_respects_smaller_existing_max_tokens(monkeypatch):
    _patch_authorize(
        monkeypatch,
        {"allowed": True, "overagesEnabled": False, "balanceUsd": 1.0},
    )
    monkeypatch.setattr(
        billing_gate,
        "_price_map",
        lambda: {"openrouter/x": ModelPrices(input=0.0, output=0.001)},
    )
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id="user_1")
    data = {"model": "openrouter/x", "messages": [], "max_tokens": 100}

    result = asyncio.run(gate.async_pre_call_hook(key, None, data, "acompletion"))
    assert result["max_tokens"] == 100


def test_pre_call_hook_fail_open_when_billing_disabled(monkeypatch):
    monkeypatch.setattr(billing_client, "billing_enabled", lambda: False)
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id="user_1")
    data = {"model": "openrouter/x", "messages": []}
    result = asyncio.run(gate.async_pre_call_hook(key, None, data, "acompletion"))
    assert result is data


def test_success_event_reports_cost(monkeypatch):
    reported = {}

    async def fake_report(user_id, amount, key, chat_id=None, message_id=None):
        reported["args"] = (user_id, amount, key)
        return True

    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "report_usage", fake_report)

    gate = billing_gate.BillingGate()
    kwargs = {
        "response_cost": 0.42,
        "litellm_call_id": "call-123",
        "litellm_params": {"metadata": {"user_api_key_user_id": "user_1"}},
    }
    asyncio.run(gate.async_log_success_event(kwargs, None, None, None))
    assert reported["args"] == ("user_1", 0.42, "usage_call-123")


def test_estimate_input_tokens_ignores_malformed_messages():
    data = {
        "messages": [
            "not-a-dict",
            {"role": "user"},
            {"role": "user", "content": None},
            {"role": "user", "content": [{"type": "text", "text": "abcd"}]},
            {"role": "user", "content": 12345},
        ]
    }
    assert billing_math.estimate_input_tokens(data) == 1


def test_estimate_input_tokens_counts_images():
    data = {
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "abcd"},
                    {"type": "image_url", "image_url": {"url": "http://x/y.png"}},
                ],
            }
        ]
    }
    assert (
        billing_math.estimate_input_tokens(data) == 1 + billing_math.IMAGE_INPUT_TOKENS
    )


def test_estimate_input_tokens_responses_input_string():
    assert billing_math.estimate_input_tokens({"input": "a" * 40}) == 10


def test_estimate_input_tokens_responses_input_list():
    data = {
        "input": [
            {"role": "user", "content": [{"type": "input_text", "text": "abcd"}]},
            {"role": "user", "content": [{"type": "input_image"}]},
        ]
    }
    assert (
        billing_math.estimate_input_tokens(data) == 1 + billing_math.IMAGE_INPUT_TOKENS
    )


def test_load_price_map_non_dict_root(tmp_path):
    config = tmp_path / "scalar.yaml"
    config.write_text("just a string", encoding="utf-8")
    assert billing_math.load_price_map(str(config)) == {}


def test_estimate_input_tokens_empty():
    assert billing_math.estimate_input_tokens({}) == 0
    assert billing_math.estimate_input_tokens({"messages": []}) == 0


def test_estimate_input_tokens_prompt_field():
    assert billing_math.estimate_input_tokens({"prompt": "a" * 8}) == 2


def test_load_price_map_missing_file(tmp_path):
    assert billing_math.load_price_map(str(tmp_path / "nope.yaml")) == {}


def test_load_price_map_malformed_yaml(tmp_path):
    config = tmp_path / "bad.yaml"
    config.write_text("model_list: [unclosed", encoding="utf-8")
    assert billing_math.load_price_map(str(config)) == {}


def test_load_price_map_skips_bad_entries(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text(
        "model_list:\n"
        "  - not-a-dict\n"
        "  - model_name: 123\n"
        "  - model_name: openrouter/ok\n"
        "    litellm_params:\n"
        "      input_cost_per_token: not-a-number\n",
        encoding="utf-8",
    )
    prices = billing_math.load_price_map(str(config))
    assert list(prices.keys()) == ["openrouter/ok"]
    assert prices["openrouter/ok"].input is None
    assert prices["openrouter/ok"].output is None
    assert billing_math.is_priced(prices["openrouter/ok"]) is False


def test_is_priced_distinguishes_free_from_unpriced():
    assert billing_math.is_priced(ModelPrices(input=0.0, output=0.0)) is True
    assert billing_math.is_priced(ModelPrices(input=0.0, output=None)) is False
    assert billing_math.is_priced(ModelPrices(input=None, output=0.001)) is False
    assert billing_math.is_priced(None) is False


def test_plan_request_budget_rejects_unpriced():
    assert (
        billing_math.plan_request_budget(
            5.0, 0, ModelPrices(input=0.0, output=None), 1.0
        ).can_afford
        is False
    )


def test_load_price_map_free_model_is_priced(tmp_path):
    config = tmp_path / "free.yaml"
    config.write_text(
        "model_list:\n"
        "  - model_name: openrouter/free\n"
        "    litellm_params:\n"
        "      input_cost_per_token: 0\n"
        "      output_cost_per_token: 0\n",
        encoding="utf-8",
    )
    prices = billing_math.load_price_map(str(config))
    assert billing_math.is_priced(prices["openrouter/free"]) is True
    budget = billing_math.plan_request_budget(0.0, 10, prices["openrouter/free"], 1.0)
    assert budget.can_afford is True
    assert budget.max_output_tokens is None


def test_model_prices_unknown_returns_none():
    prices = {"openrouter/x": ModelPrices(input=1.0, output=2.0)}
    assert billing_math.model_prices(prices, "missing") is None
    assert billing_math.model_prices(prices, None) is None
    assert billing_math.model_prices(prices, "openrouter/x") == ModelPrices(1.0, 2.0)


def test_plan_request_budget_zero_balance_rejected():
    prices = ModelPrices(input=0.0, output=0.001)
    budget = billing_math.plan_request_budget(0.0, 0, prices, 1.0)
    assert budget.can_afford is False


def test_plan_request_budget_negative_markup_falls_back():
    prices = ModelPrices(input=0.0, output=0.001)
    baseline = billing_math.plan_request_budget(1.0, 0, prices, 1.0)
    negative = billing_math.plan_request_budget(1.0, 0, prices, -3.0)
    assert negative.max_output_tokens == baseline.max_output_tokens


def test_plan_request_budget_exactly_min_tokens_boundary():
    prices = ModelPrices(input=0.0, output=0.01)
    balance = billing_math.MIN_OUTPUT_TOKENS * 0.01 / billing_math.OUTPUT_SAFETY_FACTOR
    budget = billing_math.plan_request_budget(balance + 1e-9, 0, prices, 1.0)
    assert budget.can_afford is True
    assert budget.max_output_tokens >= billing_math.MIN_OUTPUT_TOKENS


def _chunk(text):
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content=text))]
    )


async def _aiter(items):
    for item in items:
        yield item


def _drain(async_gen):
    async def run():
        collected = []
        async for item in async_gen:
            collected.append(item)
        return collected

    return asyncio.run(run())


def test_streaming_hook_passthrough_without_billing_context():
    gate = billing_gate.BillingGate()
    chunks = [_chunk("a"), _chunk("b")]
    result = _drain(
        gate.async_post_call_streaming_iterator_hook(None, _aiter(chunks), {})
    )
    assert result == chunks


def test_streaming_hook_cuts_off_when_budget_exceeded():
    gate = billing_gate.BillingGate()
    chunks = [_chunk("aaaa"), _chunk("bbbb"), _chunk("cccc")]
    request_data = {
        "ps_billing": {
            "raw_budget_usd": 0.001,
            "input_cost": 0.0,
            "output_cost_per_token": 0.001,
        }
    }
    result = _drain(
        gate.async_post_call_streaming_iterator_hook(None, _aiter(chunks), request_data)
    )
    assert len(result) == 1


def _chunk_with_cost(text, response_cost, prompt_tokens, completion_tokens, cached):
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content=text))],
        usage=SimpleNamespace(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            prompt_tokens_details=SimpleNamespace(cached_tokens=cached),
        ),
        _hidden_params={"response_cost": response_cost},
    )


def test_streaming_hook_reports_authoritative_response_cost(monkeypatch):
    reported = {}

    async def fake_report(user_id, amount, key, chat_id=None, message_id=None):
        reported["args"] = (user_id, amount, key)
        return True

    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "report_usage", fake_report)

    gate = billing_gate.BillingGate()
    final = _chunk_with_cost("done", 0.12, 40000, 500, 39000)
    chunks = [_chunk("a"), final]
    request_data = {"model": "openrouter/x", "litellm_call_id": "stream-1"}
    key = SimpleNamespace(user_id="user_1")

    _drain(
        gate.async_post_call_streaming_iterator_hook(key, _aiter(chunks), request_data)
    )

    assert reported["args"] == ("user_1", 0.12, "usage_stream-1")


def test_streaming_hook_fallback_cost_is_cache_aware(monkeypatch):
    reported = {}

    async def fake_report(user_id, amount, key, chat_id=None, message_id=None):
        reported["args"] = (user_id, amount, key)
        return True

    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "report_usage", fake_report)
    prices = ModelPrices(input=0.00001, output=0.00003, cache_read=0.000001)
    monkeypatch.setattr(billing_gate, "_price_map", lambda: {"openrouter/x": prices})

    gate = billing_gate.BillingGate()
    final = _chunk_with_cost("done", 0, 1000, 100, 900)
    request_data = {"model": "openrouter/x", "litellm_call_id": "stream-2"}
    key = SimpleNamespace(user_id="user_1")

    _drain(
        gate.async_post_call_streaming_iterator_hook(key, _aiter([final]), request_data)
    )

    expected = billing_math.usage_cost(prices, 1000, 100, 900)
    assert reported["args"] == ("user_1", pytest.approx(expected), "usage_stream-2")


def test_streaming_hook_no_cutoff_without_output_price():
    gate = billing_gate.BillingGate()
    chunks = [_chunk("aaaa"), _chunk("bbbb")]
    request_data = {
        "ps_billing": {
            "raw_budget_usd": 0.0,
            "input_cost": 0.0,
            "output_cost_per_token": 0.0,
        }
    }
    result = _drain(
        gate.async_post_call_streaming_iterator_hook(None, _aiter(chunks), request_data)
    )
    assert result == chunks


def test_strip_usage_cost_from_dict():
    response = {"usage": {"prompt_tokens": 10, "cost": 0.5, "cost_details": {"a": 1}}}
    billing_gate._strip_usage_cost(response)
    assert "cost" not in response["usage"]
    assert "cost_details" not in response["usage"]
    assert response["usage"]["prompt_tokens"] == 10


def test_strip_usage_cost_from_object():
    usage = SimpleNamespace(prompt_tokens=10, completion_tokens=5, cost=0.5)
    response = SimpleNamespace(usage=usage)
    billing_gate._strip_usage_cost(response)
    assert response.usage.cost is None
    assert response.usage.prompt_tokens == 10


def test_strip_response_cost_removes_hidden_response_cost():
    response = SimpleNamespace(
        usage={"prompt_tokens": 10, "cost": 0.5},
        _hidden_params={"response_cost": 0.5, "model": "x"},
    )
    billing_gate._strip_response_cost(response)
    assert "cost" not in response.usage
    assert "response_cost" not in response._hidden_params
    assert response._hidden_params["model"] == "x"


def test_post_call_hook_strips_cost_when_billing_disabled(monkeypatch):
    monkeypatch.setattr(billing_client, "billing_enabled", lambda: False)
    gate = billing_gate.BillingGate()
    response = SimpleNamespace(
        usage={"prompt_tokens": 10, "completion_tokens": 5, "cost": 0.5},
        _hidden_params={"response_cost": 0.5},
    )
    key = SimpleNamespace(user_id="user_1")

    result = asyncio.run(
        gate.async_post_call_success_hook({"model": "openrouter/x"}, key, response)
    )
    assert result is response
    assert "cost" not in response.usage
    assert "response_cost" not in response._hidden_params


def test_post_call_hook_reports_then_strips_cost(monkeypatch):
    reported = {}

    async def fake_report(user_id, amount, key, chat_id=None, message_id=None):
        reported["args"] = (user_id, amount, key)
        return True

    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "report_usage", fake_report)
    gate = billing_gate.BillingGate()
    response = SimpleNamespace(
        usage={"prompt_tokens": 10, "completion_tokens": 5, "cost": 0.5},
        _hidden_params={"response_cost": 0.42},
    )
    key = SimpleNamespace(user_id="user_1")

    asyncio.run(
        gate.async_post_call_success_hook(
            {"model": "openrouter/x", "litellm_call_id": "c9"}, key, response
        )
    )
    assert reported["args"] == ("user_1", 0.5, "usage_c9")
    assert "cost" not in response.usage
    assert "response_cost" not in response._hidden_params


def test_provider_cost_sums_byok_upstream_inference_cost():
    usage = {
        "prompt_tokens": 40488,
        "completion_tokens": 968,
        "cost": 0.0032,
        "is_byok": True,
        "cost_details": {"upstream_inference_cost": 0.0647},
    }
    assert billing_gate._provider_reported_cost(usage) == pytest.approx(0.0679)


def test_provider_cost_ignores_zero_upstream_for_non_byok():
    usage = {"cost": 0.019, "cost_details": {"upstream_inference_cost": 0}}
    assert billing_gate._provider_reported_cost(usage) == 0.019


def test_provider_cost_uses_upstream_alone_when_charge_is_absent():
    usage = {
        "is_byok": True,
        "cost_details": {"upstream_inference_cost": 0.0647},
    }
    assert billing_gate._provider_reported_cost(usage) == 0.0647


def test_provider_cost_is_none_without_any_reported_cost():
    assert billing_gate._provider_reported_cost({"prompt_tokens": 10}) is None
    assert billing_gate._provider_reported_cost(None) is None


def test_resolve_cost_prefers_provider_reported_cost_over_litellm():
    response = SimpleNamespace(
        usage={"prompt_tokens": 1000, "completion_tokens": 1000, "cost": 0.06},
        _hidden_params={"response_cost": 0.392},
    )
    assert billing_gate._resolve_cost("openrouter/x", response) == 0.06


def test_resolve_cost_falls_back_to_litellm_without_provider_cost():
    response = SimpleNamespace(
        usage={"prompt_tokens": 1000, "completion_tokens": 1000},
        _hidden_params={"response_cost": 0.392},
    )
    assert billing_gate._resolve_cost("openrouter/x", response) == 0.392


def test_resolve_cost_uses_streamed_reported_cost_after_stripping():
    response = SimpleNamespace(usage={"prompt_tokens": 10, "completion_tokens": 5})
    assert billing_gate._resolve_cost("openrouter/x", response, 0.06) == 0.06


def test_first_party_request_keeps_usage_cost(monkeypatch):
    monkeypatch.setenv("INTERNAL_BILLING_SECRET", "shared-secret")
    monkeypatch.setattr(billing_client, "billing_enabled", lambda: False)
    gate = billing_gate.BillingGate()
    response = SimpleNamespace(
        usage={"prompt_tokens": 10, "completion_tokens": 5, "cost": 0.06},
        _hidden_params={"response_cost": 0.42},
    )
    data = {
        "model": "openrouter/x",
        "proxy_server_request": {
            "headers": {"X-Internal-Billing-Secret": "shared-secret"}
        },
    }

    asyncio.run(
        gate.async_post_call_success_hook(data, SimpleNamespace(user_id="u"), response)
    )
    assert response.usage["cost"] == 0.06
    assert "response_cost" not in response._hidden_params


def test_third_party_request_still_loses_usage_cost(monkeypatch):
    monkeypatch.setenv("INTERNAL_BILLING_SECRET", "shared-secret")
    monkeypatch.setattr(billing_client, "billing_enabled", lambda: False)
    gate = billing_gate.BillingGate()
    response = SimpleNamespace(
        usage={"prompt_tokens": 10, "completion_tokens": 5, "cost": 0.06},
        _hidden_params={"response_cost": 0.42},
    )
    data = {
        "model": "openrouter/x",
        "proxy_server_request": {"headers": {"X-Internal-Billing-Secret": "wrong"}},
    }

    asyncio.run(
        gate.async_post_call_success_hook(data, SimpleNamespace(user_id="u"), response)
    )
    assert "cost" not in response.usage


def test_streaming_hook_reports_provider_cost_and_keeps_it_for_first_party(
    monkeypatch,
):
    monkeypatch.setenv("INTERNAL_BILLING_SECRET", "shared-secret")
    reported = {}

    async def fake_report(user_id, amount, key, chat_id=None, message_id=None):
        reported["args"] = (user_id, amount, key)
        return True

    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "report_usage", fake_report)
    gate = billing_gate.BillingGate()
    final = SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content="hi"))],
        usage={"prompt_tokens": 10, "completion_tokens": 5, "cost": 0.06},
    )
    request_data = {
        "model": "openrouter/x",
        "litellm_call_id": "s1",
        "proxy_server_request": {
            "headers": {"x-internal-billing-secret": "shared-secret"}
        },
    }

    result = _drain(
        gate.async_post_call_streaming_iterator_hook(
            SimpleNamespace(user_id="user_1"), _aiter([final]), request_data
        )
    )
    assert reported["args"] == ("user_1", 0.06, "usage_s1")
    assert result[0].usage["cost"] == 0.06


def test_streaming_hook_reports_provider_cost_even_when_stripped(monkeypatch):
    reported = {}

    async def fake_report(user_id, amount, key, chat_id=None, message_id=None):
        reported["args"] = (user_id, amount, key)
        return True

    monkeypatch.delenv("INTERNAL_BILLING_SECRET", raising=False)
    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "report_usage", fake_report)
    gate = billing_gate.BillingGate()
    final = SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content="hi"))],
        usage={"prompt_tokens": 10, "completion_tokens": 5, "cost": 0.06},
    )
    request_data = {"model": "openrouter/x", "litellm_call_id": "s2"}

    result = _drain(
        gate.async_post_call_streaming_iterator_hook(
            SimpleNamespace(user_id="user_1"), _aiter([final]), request_data
        )
    )
    assert reported["args"] == ("user_1", 0.06, "usage_s2")
    assert "cost" not in result[0].usage


def test_streaming_hook_strips_usage_cost_from_chunks(monkeypatch):
    monkeypatch.setattr(billing_client, "billing_enabled", lambda: False)
    gate = billing_gate.BillingGate()
    final = SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content="hi"))],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5, cost=0.02),
    )
    result = _drain(
        gate.async_post_call_streaming_iterator_hook(None, _aiter([final]), {})
    )
    assert result[0].usage.cost is None


def test_chunk_output_length_handles_missing_fields():
    assert billing_gate._chunk_output_length(SimpleNamespace(choices=[])) == 0
    assert billing_gate._chunk_output_length(SimpleNamespace(choices=None)) == 0
    assert billing_gate._chunk_output_length(object()) == 0
    assert billing_gate._chunk_output_length(_chunk("hello")) == 5


def test_pre_call_hook_skips_non_completion_call_types(monkeypatch):
    called = {"authorize": False}

    async def fake_authorize(user_id):
        called["authorize"] = True
        return {"allowed": False}

    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "authorize", fake_authorize)
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id="user_1")
    data = {"model": "openrouter/x", "input": "hi"}

    result = asyncio.run(gate.async_pre_call_hook(key, None, data, "embedding"))
    assert result is data
    assert called["authorize"] is False


def test_pre_call_hook_passthrough_without_user_id(monkeypatch):
    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id=None)
    data = {"model": "openrouter/x", "messages": []}
    result = asyncio.run(gate.async_pre_call_hook(key, None, data, "acompletion"))
    assert result is data


def test_pre_call_hook_fails_closed_when_authorize_none(monkeypatch):
    async def fake_authorize(user_id):
        return None

    monkeypatch.delenv("BILLING_FAIL_OPEN", raising=False)
    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "authorize", fake_authorize)
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id="user_1")
    data = {"model": "openrouter/x", "messages": []}

    with pytest.raises(HTTPException) as excinfo:
        asyncio.run(gate.async_pre_call_hook(key, None, data, "acompletion"))
    assert excinfo.value.status_code == 503
    assert excinfo.value.detail["error"]["code"] == "billing_unavailable"


def test_pre_call_hook_fail_open_when_configured(monkeypatch):
    async def fake_authorize(user_id):
        return None

    monkeypatch.setenv("BILLING_FAIL_OPEN", "true")
    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "authorize", fake_authorize)
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id="user_1")
    data = {"model": "openrouter/x", "messages": []}

    result = asyncio.run(gate.async_pre_call_hook(key, None, data, "acompletion"))
    assert result is data
    assert "ps_billing" not in result


def test_fail_open_env_parsing(monkeypatch):
    monkeypatch.delenv("BILLING_FAIL_OPEN", raising=False)
    assert billing_client.fail_open() is False
    for value in ("1", "true", "TRUE", "yes", "on"):
        monkeypatch.setenv("BILLING_FAIL_OPEN", value)
        assert billing_client.fail_open() is True
    monkeypatch.setenv("BILLING_FAIL_OPEN", "no")
    assert billing_client.fail_open() is False


def test_pre_call_hook_rejects_when_input_alone_exceeds_budget(monkeypatch):
    _patch_authorize(
        monkeypatch,
        {
            "allowed": True,
            "overagesEnabled": False,
            "balanceUsd": 0.01,
            "creditMarkup": 1.0,
        },
    )
    prices = ModelPrices(input=0.001, output=0.001)
    monkeypatch.setattr(billing_gate, "_price_map", lambda: {"openrouter/x": prices})
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id="user_1")
    data = {
        "model": "openrouter/x",
        "messages": [{"role": "user", "content": "x" * 400}],
    }

    with pytest.raises(HTTPException) as excinfo:
        asyncio.run(gate.async_pre_call_hook(key, None, data, "acompletion"))
    assert excinfo.value.status_code == 402


def test_success_event_skips_zero_and_negative_cost(monkeypatch):
    calls = []

    async def fake_report(user_id, amount, key, chat_id=None, message_id=None):
        calls.append((user_id, amount, key))
        return True

    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "report_usage", fake_report)
    gate = billing_gate.BillingGate()

    for cost in (0, -0.5, None, "nan"):
        kwargs = {
            "response_cost": cost,
            "litellm_call_id": "c1",
            "litellm_params": {"metadata": {"user_api_key_user_id": "user_1"}},
        }
        asyncio.run(gate.async_log_success_event(kwargs, None, None, None))
    assert calls == []


def test_success_event_skips_without_user_id(monkeypatch):
    calls = []

    async def fake_report(user_id, amount, key, chat_id=None, message_id=None):
        calls.append((user_id, amount, key))
        return True

    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "report_usage", fake_report)
    gate = billing_gate.BillingGate()
    kwargs = {"response_cost": 0.5, "litellm_call_id": "c1", "litellm_params": {}}
    asyncio.run(gate.async_log_success_event(kwargs, None, None, None))
    assert calls == []


def test_success_event_extracts_user_from_proxy_body(monkeypatch):
    calls = []

    async def fake_report(user_id, amount, key, chat_id=None, message_id=None):
        calls.append((user_id, amount, key))
        return True

    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "report_usage", fake_report)
    gate = billing_gate.BillingGate()
    kwargs = {
        "response_cost": 0.5,
        "litellm_call_id": "c1",
        "litellm_params": {"proxy_server_request": {"body": {"user": "user_9"}}},
    }
    asyncio.run(gate.async_log_success_event(kwargs, None, None, None))
    assert calls == [("user_9", 0.5, "usage_c1")]


class _RaisingAsyncClient:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, *args, **kwargs):
        raise billing_client.httpx.ConnectError("boom")


def test_authorize_returns_none_on_transport_error(monkeypatch):
    monkeypatch.setenv("INTERNAL_BILLING_SECRET", "s")
    monkeypatch.setenv("ACCOUNT_DASHBOARD_URL", "http://localhost:3000")
    billing_client._dashboard_base_url.cache_clear()
    monkeypatch.setattr(billing_client.httpx, "AsyncClient", _RaisingAsyncClient)
    assert asyncio.run(billing_client.authorize("user_1")) is None


def test_authorize_returns_none_on_non_200(monkeypatch):
    _configure_billing(monkeypatch)
    _FakeAsyncClient.status_code = 500
    _FakeAsyncClient.payload = {"error": "boom"}
    assert asyncio.run(billing_client.authorize("user_1")) is None


def test_authorize_returns_none_on_invalid_json(monkeypatch):
    _configure_billing(monkeypatch)
    _FakeAsyncClient.status_code = 200
    _FakeAsyncClient.payload = None
    assert asyncio.run(billing_client.authorize("user_1")) is None


def test_authorize_returns_none_for_empty_user(monkeypatch):
    _configure_billing(monkeypatch)
    assert asyncio.run(billing_client.authorize("")) is None


def test_report_usage_returns_false_on_non_200(monkeypatch):
    _configure_billing(monkeypatch)
    _FakeAsyncClient.status_code = 500
    _FakeAsyncClient.payload = {}
    assert asyncio.run(billing_client.report_usage("user_1", 0.5, "k")) is False


def test_report_usage_returns_false_without_key(monkeypatch):
    _configure_billing(monkeypatch)
    assert asyncio.run(billing_client.report_usage("user_1", 0.5, "")) is False


def test_billing_enabled_reflects_env(monkeypatch):
    monkeypatch.delenv("INTERNAL_BILLING_SECRET", raising=False)
    assert billing_client.billing_enabled() is False
    monkeypatch.setenv("INTERNAL_BILLING_SECRET", "s")
    assert billing_client.billing_enabled() is True


def test_scheme_for_host_variants():
    assert billing_client._scheme_for_host("localhost:3000") == "http://"
    assert billing_client._scheme_for_host("127.0.0.1:3000") == "http://"
    assert billing_client._scheme_for_host("dash.parashell.cloud") == "https://"
    assert billing_client._scheme_for_host("https://dash.parashell.cloud") == ""


def test_pre_call_hook_rejects_unpriced_model(monkeypatch):
    _patch_authorize(
        monkeypatch,
        {"allowed": True, "overagesEnabled": False, "balanceUsd": 5.0},
    )
    monkeypatch.setattr(billing_gate, "_price_map", lambda: {})
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id="user_1")
    data = {"model": "openrouter/unknown", "messages": []}

    with pytest.raises(HTTPException) as excinfo:
        asyncio.run(gate.async_pre_call_hook(key, None, data, "acompletion"))
    assert excinfo.value.status_code == 502
    assert excinfo.value.detail["error"]["code"] == "model_not_priced"


def test_pre_call_hook_responses_uses_max_output_tokens(monkeypatch):
    _patch_authorize(
        monkeypatch,
        {"allowed": True, "overagesEnabled": False, "balanceUsd": 1.0},
    )
    prices = ModelPrices(input=0.0, output=0.001)
    monkeypatch.setattr(billing_gate, "_price_map", lambda: {"openrouter/x": prices})
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id="user_1")
    data = {"model": "openrouter/x", "input": "hello"}

    result = asyncio.run(gate.async_pre_call_hook(key, None, data, "aresponses"))
    assert "max_output_tokens" in result
    assert "max_tokens" not in result


class _SequenceAsyncClient:
    statuses = []
    calls = 0

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, *args, **kwargs):
        idx = _SequenceAsyncClient.calls
        _SequenceAsyncClient.calls += 1
        status = _SequenceAsyncClient.statuses[
            min(idx, len(_SequenceAsyncClient.statuses) - 1)
        ]
        if isinstance(status, Exception):
            raise status
        payload = {"reported": True} if status == 200 else {}
        return _FakeResponse(status, payload)


def test_report_usage_retries_then_succeeds(monkeypatch):
    _configure_billing(monkeypatch)
    monkeypatch.setattr(billing_client.httpx, "AsyncClient", _SequenceAsyncClient)

    async def no_sleep(_seconds):
        return None

    monkeypatch.setattr(billing_client.asyncio, "sleep", no_sleep)
    _SequenceAsyncClient.calls = 0
    _SequenceAsyncClient.statuses = [500, 200]

    ok = asyncio.run(billing_client.report_usage("user_1", 0.5, "k"))
    assert ok is True
    assert _SequenceAsyncClient.calls == 2


def test_report_usage_gives_up_after_max_attempts(monkeypatch):
    _configure_billing(monkeypatch)
    monkeypatch.setattr(billing_client.httpx, "AsyncClient", _SequenceAsyncClient)

    async def no_sleep(_seconds):
        return None

    monkeypatch.setattr(billing_client.asyncio, "sleep", no_sleep)
    _SequenceAsyncClient.calls = 0
    _SequenceAsyncClient.statuses = [500]

    ok = asyncio.run(billing_client.report_usage("user_1", 0.5, "k"))
    assert ok is False
    assert _SequenceAsyncClient.calls == billing_client._MAX_REPORT_ATTEMPTS


def test_report_usage_no_retry_on_client_error(monkeypatch):
    _configure_billing(monkeypatch)
    monkeypatch.setattr(billing_client.httpx, "AsyncClient", _SequenceAsyncClient)
    _SequenceAsyncClient.calls = 0
    _SequenceAsyncClient.statuses = [400]

    ok = asyncio.run(billing_client.report_usage("user_1", 0.5, "k"))
    assert ok is False
    assert _SequenceAsyncClient.calls == 1


def test_pre_call_hook_rejects_present_but_unpriced_output(monkeypatch):
    _patch_authorize(
        monkeypatch,
        {"allowed": True, "overagesEnabled": False, "balanceUsd": 5.0},
    )
    monkeypatch.setattr(
        billing_gate,
        "_price_map",
        lambda: {"openrouter/x": ModelPrices(input=0.0, output=None)},
    )
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id="user_1")
    data = {"model": "openrouter/x", "messages": []}

    with pytest.raises(HTTPException) as excinfo:
        asyncio.run(gate.async_pre_call_hook(key, None, data, "acompletion"))
    assert excinfo.value.status_code == 502
    assert excinfo.value.detail["error"]["code"] == "model_not_priced"


def test_total_spend_excludes_upstream_when_not_byok():
    data = {"total_cost": 0.0015, "upstream_inference_cost": 0.0012, "is_byok": False}
    assert openrouter_usage.total_spend_usd(data) == 0.0015


def test_total_spend_adds_upstream_for_byok():
    data = {"total_cost": 0.0032, "upstream_inference_cost": 0.0647, "is_byok": True}
    assert openrouter_usage.total_spend_usd(data) == pytest.approx(0.0679)


def test_total_spend_falls_back_to_usage_field():
    assert openrouter_usage.total_spend_usd({"usage": 0.0015}) == 0.0015


def test_total_spend_is_none_without_cost():
    assert openrouter_usage.total_spend_usd({"is_byok": True}) is None
    assert openrouter_usage.total_spend_usd(None) is None


def test_provider_reported_cost_ignores_upstream_when_not_byok():
    usage = {
        "cost": 0.019,
        "is_byok": False,
        "cost_details": {"upstream_inference_cost": 0.0647},
    }
    assert billing_gate._provider_reported_cost(usage) == 0.019


def test_generation_id_only_accepts_openrouter_ids():
    assert billing_gate._generation_id({"id": "gen-abc"}) == "gen-abc"
    assert billing_gate._generation_id({"id": "chatcmpl-abc"}) is None
    assert billing_gate._generation_id({}) is None


def test_authoritative_cost_looks_up_generation_when_stream_drops_cost(monkeypatch):
    async def fake_fetch(generation_id):
        assert generation_id == "gen-xyz"
        return 0.0679

    monkeypatch.setattr(openrouter_usage, "fetch_generation_cost", fake_fetch)
    response = SimpleNamespace(
        id="gen-xyz",
        usage={"prompt_tokens": 40488, "completion_tokens": 968},
        _hidden_params={"response_cost": 0.2140385},
    )
    cost = asyncio.run(billing_gate._authoritative_cost("openrouter/x", response))
    assert cost == 0.0679


def test_authoritative_cost_prefers_inline_cost_over_lookup(monkeypatch):
    async def fail_fetch(generation_id):
        raise AssertionError("lookup must not run when inline cost is present")

    monkeypatch.setattr(openrouter_usage, "fetch_generation_cost", fail_fetch)
    response = SimpleNamespace(
        id="gen-xyz",
        usage={"cost": 0.02, "is_byok": False},
        _hidden_params={"response_cost": 0.21},
    )
    cost = asyncio.run(billing_gate._authoritative_cost("openrouter/x", response))
    assert cost == 0.02


def test_authoritative_cost_falls_back_to_litellm_when_lookup_fails(monkeypatch):
    async def none_fetch(generation_id):
        return None

    monkeypatch.setattr(openrouter_usage, "fetch_generation_cost", none_fetch)
    response = SimpleNamespace(
        id="gen-xyz",
        usage={"prompt_tokens": 10, "completion_tokens": 5},
        _hidden_params={"response_cost": 0.21},
    )
    cost = asyncio.run(billing_gate._authoritative_cost("openrouter/x", response))
    assert cost == 0.21


def test_streaming_hook_uses_generation_lookup_when_cost_is_absent(monkeypatch):
    reported = {}

    async def fake_report(user_id, amount, key, chat_id=None, message_id=None):
        reported["args"] = (user_id, amount, key)
        return True

    async def fake_fetch(generation_id):
        return 0.0679

    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "report_usage", fake_report)
    monkeypatch.setattr(openrouter_usage, "fetch_generation_cost", fake_fetch)
    gate = billing_gate.BillingGate()
    final = SimpleNamespace(
        id="gen-stream",
        choices=[SimpleNamespace(delta=SimpleNamespace(content="hi"))],
        usage={"prompt_tokens": 40488, "completion_tokens": 968},
    )
    request_data = {"model": "openrouter/x", "litellm_call_id": "s3"}

    _drain(
        gate.async_post_call_streaming_iterator_hook(
            SimpleNamespace(user_id="user_1"), _aiter([final]), request_data
        )
    )
    assert reported["args"] == ("user_1", 0.0679, "usage_s3")


def _correlated_request(chat_id, message_id):
    return {
        "model": "openrouter/x",
        "litellm_call_id": "corr1",
        "proxy_server_request": {
            "headers": {
                "X-Parashell-Chat-Id": chat_id,
                "X-Parashell-Message-Id": message_id,
            }
        },
    }


def test_correlation_reads_chat_and_message_headers():
    data = _correlated_request("chat-9", "msg-9")
    assert billing_gate._correlation(data) == ("chat-9", "msg-9")


def test_correlation_is_none_without_headers():
    assert billing_gate._correlation({}) == (None, None)
    assert billing_gate._correlation({"proxy_server_request": {}}) == (None, None)


def test_post_call_hook_forwards_correlation(monkeypatch):
    reported = {}

    async def fake_report(user_id, amount, key, chat_id=None, message_id=None):
        reported["args"] = (user_id, amount, key, chat_id, message_id)
        return True

    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "report_usage", fake_report)
    gate = billing_gate.BillingGate()
    response = SimpleNamespace(
        usage={"cost": 0.05, "is_byok": False}, _hidden_params={}
    )

    asyncio.run(
        gate.async_post_call_success_hook(
            _correlated_request("chat-9", "msg-9"),
            SimpleNamespace(user_id="user_1"),
            response,
        )
    )
    assert reported["args"] == ("user_1", 0.05, "usage_corr1", "chat-9", "msg-9")


def test_streaming_hook_forwards_correlation(monkeypatch):
    reported = {}

    async def fake_report(user_id, amount, key, chat_id=None, message_id=None):
        reported["args"] = (user_id, amount, key, chat_id, message_id)
        return True

    monkeypatch.setattr(billing_client, "billing_enabled", lambda: True)
    monkeypatch.setattr(billing_client, "report_usage", fake_report)
    gate = billing_gate.BillingGate()
    final = SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content="hi"))],
        usage={"cost": 0.05, "is_byok": False},
    )

    _drain(
        gate.async_post_call_streaming_iterator_hook(
            SimpleNamespace(user_id="user_1"),
            _aiter([final]),
            _correlated_request("chat-9", "msg-9"),
        )
    )
    assert reported["args"] == ("user_1", 0.05, "usage_corr1", "chat-9", "msg-9")
