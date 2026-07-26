import hmac
import logging
import os
from functools import lru_cache

from fastapi import HTTPException
from litellm.integrations.custom_logger import CustomLogger

import billing_client
import billing_math
import openrouter_usage

_logger = logging.getLogger("parashell.billing")

_CONFIG_PATH = os.environ.get("LITELLM_CONFIG_PATH", "/app/generated_config.yaml")
_INSUFFICIENT_CREDITS_MESSAGE = (
    "You've used all of your Parashell credits. Upgrade your plan to keep going."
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

_FIRST_PARTY_HEADER = "x-internal-billing-secret"
_CHAT_ID_HEADER = "x-parashell-chat-id"
_MESSAGE_ID_HEADER = "x-parashell-message-id"


@lru_cache(maxsize=1)
def _price_map() -> dict[str, billing_math.ModelPrices]:
    return billing_math.load_price_map(_CONFIG_PATH)


@lru_cache(maxsize=1)
def _limits_map() -> dict[str, billing_math.ModelLimits]:
    return billing_math.load_limits_map(_CONFIG_PATH)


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


def _response_usage(obj):
    usage = getattr(obj, "usage", None)
    if usage is None and isinstance(obj, dict):
        usage = obj.get("usage")
    return usage


def _positive_float(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if value <= 0:
        return None
    return float(value)


def _field(obj, name):
    value = getattr(obj, name, None)
    if value is None and isinstance(obj, dict):
        value = obj.get(name)
    return value


def _upstream_inference_cost(usage) -> float | None:
    details = _field(usage, "cost_details")
    if details is None:
        return None
    return _positive_float(_field(details, "upstream_inference_cost"))


def _provider_reported_cost(usage) -> float | None:
    if usage is None:
        return None
    charged = _positive_float(_field(usage, "cost"))
    upstream = (
        _upstream_inference_cost(usage) if _field(usage, "is_byok") is True else None
    )
    if charged is None and upstream is None:
        return None
    return (charged or 0.0) + (upstream or 0.0)


def _header_value(request_data, name: str) -> str | None:
    for key, value in _request_headers(request_data).items():
        if not isinstance(key, str) or key.lower() != name:
            continue
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _correlation(request_data) -> tuple[str | None, str | None]:
    return (
        _header_value(request_data, _CHAT_ID_HEADER),
        _header_value(request_data, _MESSAGE_ID_HEADER),
    )


def _generation_id(obj) -> str | None:
    value = _field(obj, "id")
    if isinstance(value, str) and value.startswith("gen-"):
        return value
    return None


def _request_headers(request_data) -> dict:
    if not isinstance(request_data, dict):
        return {}
    proxy_request = request_data.get("proxy_server_request")
    if not isinstance(proxy_request, dict):
        return {}
    headers = proxy_request.get("headers")
    return headers if isinstance(headers, dict) else {}


def _is_first_party(request_data) -> bool:
    secret = os.environ.get("INTERNAL_BILLING_SECRET", "").strip()
    if not secret:
        return False
    for name, value in _request_headers(request_data).items():
        if not isinstance(name, str) or name.lower() != _FIRST_PARTY_HEADER:
            continue
        if not isinstance(value, str):
            continue
        return hmac.compare_digest(value.strip(), secret)
    return False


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


def _cached_tokens(usage) -> int:
    details = getattr(usage, "prompt_tokens_details", None)
    if details is None and isinstance(usage, dict):
        details = usage.get("prompt_tokens_details")
    cached = getattr(details, "cached_tokens", None)
    if cached is None and isinstance(details, dict):
        cached = details.get("cached_tokens")
    try:
        return int(cached or 0)
    except (TypeError, ValueError):
        return 0


def _usage_tokens(usage) -> tuple[int, int, int]:
    prompt = getattr(usage, "prompt_tokens", None)
    completion = getattr(usage, "completion_tokens", None)
    if prompt is None and isinstance(usage, dict):
        prompt = usage.get("prompt_tokens")
        completion = usage.get("completion_tokens")
    try:
        return int(prompt or 0), int(completion or 0), _cached_tokens(usage)
    except (TypeError, ValueError):
        return 0, 0, 0


def _cost_from_usage(model, usage) -> float | None:
    if usage is None:
        return None
    prices = billing_math.model_prices(_price_map(), model)
    if not billing_math.is_priced(prices):
        return None
    prompt_tokens, completion_tokens, cached_tokens = _usage_tokens(usage)
    if prompt_tokens <= 0 and completion_tokens <= 0:
        return None
    return billing_math.usage_cost(
        prices, prompt_tokens, completion_tokens, cached_tokens
    )


def _litellm_cost(response) -> float | None:
    hidden = getattr(response, "_hidden_params", None)
    if isinstance(hidden, dict):
        cost = hidden.get("response_cost")
        if isinstance(cost, (int, float)) and cost > 0:
            return float(cost)
    return None


def _resolve_cost(model, response, reported_cost: float | None = None) -> float | None:
    if reported_cost is not None and reported_cost > 0:
        return reported_cost
    usage = _response_usage(response)
    provider_cost = _provider_reported_cost(usage)
    if provider_cost is not None:
        return provider_cost
    cache_aware_cost = _cost_from_usage(model, usage)
    if cache_aware_cost is not None:
        return cache_aware_cost
    return _litellm_cost(response)


async def _authoritative_cost(
    model,
    response,
    reported_cost: float | None = None,
    generation_id: str | None = None,
) -> float | None:
    if reported_cost is not None and reported_cost > 0:
        return reported_cost
    provider_cost = _provider_reported_cost(_response_usage(response))
    if provider_cost is not None:
        return provider_cost
    if generation_id is None:
        generation_id = _generation_id(response)
    if generation_id:
        looked_up = await openrouter_usage.fetch_generation_cost(generation_id)
        if looked_up is not None:
            return looked_up
        _logger.error(
            "openrouter cost unavailable for generation %s (model=%r); "
            "falling back to local estimate",
            generation_id,
            model,
        )
    else:
        _logger.error(
            "no openrouter generation id on response (model=%r, id=%r); "
            "falling back to local estimate",
            model,
            _field(response, "id"),
        )
    return _resolve_cost(model, response)


def _strip_usage_cost(obj) -> None:
    usage = _response_usage(obj)
    if isinstance(usage, dict):
        usage.pop("cost", None)
        usage.pop("cost_details", None)
    elif usage is not None:
        for field in ("cost", "cost_details"):
            try:
                if hasattr(usage, field):
                    setattr(usage, field, None)
            except (AttributeError, TypeError, ValueError):
                pass


def _strip_response_cost(response, keep_usage_cost: bool = False) -> None:
    if not keep_usage_cost:
        _strip_usage_cost(response)
    hidden = getattr(response, "_hidden_params", None)
    if isinstance(hidden, dict):
        hidden.pop("response_cost", None)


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
            capped = billing_math.clamp_output_tokens(
                budget.max_output_tokens,
                billing_math.model_limits(_limits_map(), data.get("model")),
                input_tokens,
            )
            existing_max = data.get(cap_field)
            if isinstance(existing_max, int) and existing_max > 0:
                data[cap_field] = min(existing_max, capped)
            else:
                data[cap_field] = capped

        data["ps_billing"] = {
            "user_id": user_id,
            "raw_budget_usd": billing_math.raw_budget_usd(balance_usd, credit_markup),
            "input_cost": input_cost,
            "output_cost_per_token": prices.output,
        }
        return data

    async def async_post_call_success_hook(self, data, user_api_key_dict, response):
        try:
            if billing_client.billing_enabled():
                user_id = getattr(user_api_key_dict, "user_id", None)
                model = data.get("model") if isinstance(data, dict) else None
                cost = await _authoritative_cost(model, response)
                call_id = (
                    data.get("litellm_call_id") if isinstance(data, dict) else None
                )
                chat_id, message_id = _correlation(data)
                await self._do_report(
                    user_id,
                    cost,
                    call_id,
                    model,
                    "post_call",
                    chat_id,
                    message_id,
                )
        except Exception:
            _logger.exception(
                "billing usage reporting crashed in async_post_call_success_hook"
            )
        _strip_response_cost(response, keep_usage_cost=_is_first_party(data))
        return response

    async def async_post_call_streaming_iterator_hook(
        self,
        user_api_key_dict,
        response,
        request_data: dict,
    ):
        billing = request_data.get("ps_billing")
        cap_enabled = bool(billing)
        raw_budget = (
            float(billing.get("raw_budget_usd", 0.0) or 0.0) if billing else 0.0
        )
        input_cost = float(billing.get("input_cost", 0.0) or 0.0) if billing else 0.0
        output_cost = (
            float(billing.get("output_cost_per_token", 0.0) or 0.0) if billing else 0.0
        )
        budget = raw_budget * billing_math.OUTPUT_SAFETY_FACTOR

        first_party = _is_first_party(request_data)
        output_chars = 0
        final_item = None
        reported_cost = None
        generation_id = None
        async for item in response:
            item_usage = _response_usage(item)
            chunk_cost = _provider_reported_cost(item_usage)
            if chunk_cost is not None:
                reported_cost = chunk_cost
            if generation_id is None:
                generation_id = _generation_id(item)
            if not first_party:
                _strip_usage_cost(item)
            yield item
            if item_usage is not None:
                final_item = item
            if cap_enabled and output_cost > 0:
                output_chars += _chunk_output_length(item)
                if (
                    billing_math.running_cost(input_cost, output_chars, output_cost)
                    >= budget
                ):
                    break

        try:
            user_id = getattr(user_api_key_dict, "user_id", None)
            model = (
                request_data.get("model") if isinstance(request_data, dict) else None
            )
            cost = await _authoritative_cost(
                model, final_item, reported_cost, generation_id
            )
            call_id = (
                request_data.get("litellm_call_id")
                if isinstance(request_data, dict)
                else None
            )
            chat_id, message_id = _correlation(request_data)
            await self._do_report(
                user_id, cost, call_id, model, "stream", chat_id, message_id
            )
        except Exception:
            _logger.exception(
                "billing usage reporting crashed in streaming iterator hook"
            )

    async def _do_report(
        self,
        user_id,
        cost,
        call_id,
        model,
        source,
        chat_id=None,
        message_id=None,
    ):
        if not billing_client.billing_enabled():
            return
        if not user_id:
            _logger.warning("billing usage skipped (%s): no user_id", source)
            return
        if cost is None or cost <= 0:
            _logger.warning(
                "billing usage skipped (%s) for %s: no positive cost (model=%r)",
                source,
                user_id,
                model,
            )
            return
        key = f"usage_{call_id}" if call_id else ""
        if not key:
            _logger.warning(
                "billing usage skipped (%s) for %s: missing litellm_call_id",
                source,
                user_id,
            )
            return
        _logger.info(
            "billing usage reporting (%s) for %s: %.6f usd (key %s, model %s)",
            source,
            user_id,
            cost,
            key,
            model,
        )
        await billing_client.report_usage(user_id, cost, key, chat_id, message_id)

    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        try:
            await self._report_success_usage(kwargs, response_obj)
        except Exception:
            _logger.exception(
                "billing usage reporting crashed in async_log_success_event"
            )
            raise

    async def _report_success_usage(self, kwargs: dict, response_obj=None):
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

        cost = _provider_reported_cost(_response_usage(response_obj))
        if cost is None:
            generation_id = _generation_id(response_obj)
            if generation_id:
                cost = await openrouter_usage.fetch_generation_cost(generation_id)
        if cost is None:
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
        chat_id, message_id = _correlation(kwargs.get("litellm_params") or {})
        await billing_client.report_usage(
            user_id, cost, idempotency_key, chat_id, message_id
        )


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
