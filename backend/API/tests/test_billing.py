import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import billing_client
import billing_gate
import billing_math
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
    assert result["ps_billing"]["overages_enabled"] is False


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


def test_pre_call_hook_passthrough_when_overages_enabled(monkeypatch):
    _patch_authorize(
        monkeypatch,
        {"allowed": True, "overagesEnabled": True, "balanceUsd": 0.0},
    )
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id="user_1")
    data = {"model": "openrouter/x", "messages": []}

    result = asyncio.run(gate.async_pre_call_hook(key, None, data, "acompletion"))
    assert "max_tokens" not in result
    assert "ps_billing" not in result


def test_pre_call_hook_fail_open_when_billing_disabled(monkeypatch):
    monkeypatch.setattr(billing_client, "billing_enabled", lambda: False)
    gate = billing_gate.BillingGate()
    key = SimpleNamespace(user_id="user_1")
    data = {"model": "openrouter/x", "messages": []}
    result = asyncio.run(gate.async_pre_call_hook(key, None, data, "acompletion"))
    assert result is data


def test_success_event_reports_cost(monkeypatch):
    reported = {}

    async def fake_report(user_id, amount, key):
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
