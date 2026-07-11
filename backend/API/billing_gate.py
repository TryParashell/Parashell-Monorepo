import logging
import os
from functools import lru_cache

from fastapi import HTTPException
from litellm.integrations.custom_logger import CustomLogger

import billing_client
import billing_math

_logger = logging.getLogger("parashell.billing")

_CONFIG_PATH = os.environ.get("LITELLM_CONFIG_PATH", "/app/generated_config.yaml")
_INSUFFICIENT_CREDITS_MESSAGE = (
    "You've used all of your Parashell credits. Upgrade your plan or enable "
    "usage overages in your account dashboard to keep going."
)

_COMPLETION_CALL_TYPES = {
    "completion",
    "acompletion",
    "text_completion",
    "atext_completion",
    "chat_completion",
    "responses",
    "aresponses",
}

_RESPONSES_CALL_TYPES = {"responses", "aresponses"}


@lru_cache(maxsize=1)
def _price_map() -> dict[str, billing_math.ModelPrices]:
    return billing_math.load_price_map(_CONFIG_PATH)


def _insufficient_credits() -> HTTPException:
    return HTTPException(
        status_code=402,
        detail={
            "error": {
                "message": _INSUFFICIENT_CREDITS_MESSAGE,
                "type": "insufficient_credits",
                "code": "insufficient_credits",
            }
        },
    )


def _billing_unavailable() -> HTTPException:
    return HTTPException(
        status_code=503,
        detail={
            "error": {
                "message": (
                    "Billing is temporarily unavailable. Please try again shortly."
                ),
                "type": "billing_unavailable",
                "code": "billing_unavailable",
            }
        },
    )


def _model_not_priced() -> HTTPException:
    return HTTPException(
        status_code=502,
        detail={
            "error": {
                "message": (
                    "This model is not available for billing right now. "
                    "Please try a different model."
                ),
                "type": "model_not_priced",
                "code": "model_not_priced",
            }
        },
    )


def _extract_response_cost(kwargs: dict) -> float | None:
    standard = kwargs.get("standard_logging_object")
    if isinstance(standard, dict):
        cost = standard.get("response_cost")
        if isinstance(cost, (int, float)):
            return float(cost)
    cost = kwargs.get("response_cost")
    if isinstance(cost, (int, float)):
        return float(cost)
    return None


def _extract_user_id(kwargs: dict) -> str | None:
    standard = kwargs.get("standard_logging_object")
    if isinstance(standard, dict):
        standard_metadata = standard.get("metadata")
        if isinstance(standard_metadata, dict):
            value = standard_metadata.get("user_api_key_user_id")
            if isinstance(value, str) and value:
                return value
    litellm_params = kwargs.get("litellm_params") or {}
    metadata = litellm_params.get("metadata") or {}
    for key in ("user_api_key_user_id", "user_id"):
        value = metadata.get(key)
        if isinstance(value, str) and value:
            return value
    proxy_request = litellm_params.get("proxy_server_request") or {}
    body = proxy_request.get("body") if isinstance(proxy_request, dict) else None
    if isinstance(body, dict):
        value = body.get("user")
        if isinstance(value, str) and value:
            return value
    return None


class BillingGate(CustomLogger):
    async def async_pre_call_hook(
        self,
        user_api_key_dict,
        cache,
        data: dict,
        call_type: str,
    ):
        if not billing_client.billing_enabled():
            return data
        if call_type not in _COMPLETION_CALL_TYPES:
            return data

        user_id = getattr(user_api_key_dict, "user_id", None)
        if not user_id:
            return data

        decision = await billing_client.authorize(user_id)
        if decision is None:
            if billing_client.fail_open():
                _logger.warning(
                    "billing authorize unavailable for %s; failing open", user_id
                )
                return data
            _logger.error(
                "billing authorize unavailable for %s; failing closed with 503",
                user_id,
            )
            raise _billing_unavailable()

        if not decision.get("allowed", False):
            raise _insufficient_credits()

        if decision.get("overagesEnabled", False):
            return data

        balance_usd = float(decision.get("balanceUsd", 0.0) or 0.0)
        credit_markup = float(decision.get("creditMarkup", 1.0) or 1.0)
        prices = billing_math.model_prices(_price_map(), data.get("model"))
        if not billing_math.is_priced(prices):
            raise _model_not_priced()

        input_tokens = billing_math.estimate_input_tokens(data)
        input_cost = input_tokens * prices.input

        budget = billing_math.plan_request_budget(
            balance_usd, input_tokens, prices, credit_markup
        )
        if not budget.can_afford:
            raise _insufficient_credits()

        if budget.max_output_tokens is not None:
            cap_field = (
                "max_output_tokens"
                if call_type in _RESPONSES_CALL_TYPES
                else "max_tokens"
            )
            existing_max = data.get(cap_field)
            if isinstance(existing_max, int) and existing_max > 0:
                data[cap_field] = min(existing_max, budget.max_output_tokens)
            else:
                data[cap_field] = budget.max_output_tokens

        data["ps_billing"] = {
            "user_id": user_id,
            "raw_budget_usd": billing_math.raw_budget_usd(balance_usd, credit_markup),
            "overages_enabled": False,
            "input_cost": input_cost,
            "output_cost_per_token": prices.output,
        }
        return data

    async def async_post_call_streaming_iterator_hook(
        self,
        user_api_key_dict,
        response,
        request_data: dict,
    ):
        billing = request_data.get("ps_billing")
        if not billing or billing.get("overages_enabled", True):
            async for item in response:
                yield item
            return

        raw_budget = float(billing.get("raw_budget_usd", 0.0) or 0.0)
        input_cost = float(billing.get("input_cost", 0.0) or 0.0)
        output_cost = float(billing.get("output_cost_per_token", 0.0) or 0.0)
        budget = raw_budget * billing_math.OUTPUT_SAFETY_FACTOR

        output_chars = 0
        async for item in response:
            yield item
            if output_cost <= 0:
                continue
            output_chars += _chunk_output_length(item)
            if (
                billing_math.running_cost(input_cost, output_chars, output_cost)
                >= budget
            ):
                return

    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        try:
            await self._report_success_usage(kwargs)
        except Exception:
            _logger.exception(
                "billing usage reporting crashed in async_log_success_event"
            )
            raise

    async def _report_success_usage(self, kwargs: dict):
        _logger.info(
            "billing success event fired (model=%s, call_id=%s, stream=%s, enabled=%s)",
            kwargs.get("model"),
            kwargs.get("litellm_call_id"),
            kwargs.get("stream"),
            billing_client.billing_enabled(),
        )
        if not billing_client.billing_enabled():
            _logger.warning(
                "billing usage skipped: billing disabled "
                "(INTERNAL_BILLING_SECRET not set)"
            )
            return

        cost = _extract_response_cost(kwargs)
        if cost is None or cost <= 0:
            _logger.warning(
                "billing usage skipped: no positive response_cost (cost=%r, model=%r)",
                cost,
                kwargs.get("model"),
            )
            return

        user_id = _extract_user_id(kwargs)
        if not user_id:
            _logger.warning(
                "billing usage skipped: could not extract user_id from success event"
            )
            return

        call_id = kwargs.get("litellm_call_id") or ""
        idempotency_key = f"usage_{call_id}" if call_id else ""
        if not idempotency_key:
            _logger.warning(
                "billing usage skipped for %s: missing litellm_call_id", user_id
            )
            return

        _logger.info(
            "billing usage reporting for %s: %.6f usd (key %s, model %s)",
            user_id,
            cost,
            idempotency_key,
            kwargs.get("model"),
        )
        await billing_client.report_usage(user_id, cost, idempotency_key)


def _chunk_output_length(chunk) -> int:
    try:
        choices = getattr(chunk, "choices", None)
        if not choices:
            return 0
        delta = getattr(choices[0], "delta", None)
        content = getattr(delta, "content", None) if delta is not None else None
        if isinstance(content, str):
            return len(content)
    except (AttributeError, IndexError, TypeError):
        return 0
    return 0


billing_gate_instance = BillingGate()
