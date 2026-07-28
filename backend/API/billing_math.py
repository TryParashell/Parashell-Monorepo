import math
from dataclasses import dataclass

import yaml

CHARS_PER_TOKEN = 4.0
OUTPUT_SAFETY_FACTOR = 0.95
MIN_OUTPUT_TOKENS = 16
IMAGE_INPUT_TOKENS = 1000

_IMAGE_PART_TYPES = {"image_url", "input_image", "image", "image_file"}


@dataclass(frozen=True)
class ModelPrices:
    input: float | None
    output: float | None
    cache_read: float | None = None


@dataclass(frozen=True)
class RequestBudget:
    can_afford: bool
    max_output_tokens: int | None


@dataclass(frozen=True)
class ModelLimits:
    max_output_tokens: int | None
    context_length: int | None


def is_priced(prices: "ModelPrices | None") -> bool:
    return prices is not None and prices.input is not None and prices.output is not None


def load_price_map(config_path: str) -> dict[str, ModelPrices]:
    prices: dict[str, ModelPrices] = {}
    try:
        with open(config_path, "r", encoding="utf-8") as handle:
            config = yaml.safe_load(handle)
    except (OSError, yaml.YAMLError):
        return prices

    if not isinstance(config, dict):
        return prices

    for entry in config.get("model_list", []) or []:
        if not isinstance(entry, dict):
            continue
        name = entry.get("model_name")
        params = entry.get("litellm_params") or {}
        if not isinstance(name, str) or not isinstance(params, dict):
            continue
        input_cost = params.get("input_cost_per_token")
        output_cost = params.get("output_cost_per_token")
        cache_read_cost = params.get("cache_read_input_token_cost")
        prices[name] = ModelPrices(
            input=float(input_cost) if isinstance(input_cost, (int, float)) else None,
            output=(
                float(output_cost) if isinstance(output_cost, (int, float)) else None
            ),
            cache_read=(
                float(cache_read_cost)
                if isinstance(cache_read_cost, (int, float))
                else None
            ),
        )
    return prices


def model_prices(
    prices: dict[str, ModelPrices], model: str | None
) -> ModelPrices | None:
    if not model:
        return None
    return prices.get(model)


def _positive_int(value) -> int | None:
    if isinstance(value, (int, float)) and value > 0:
        return int(value)
    return None


def load_limits_map(config_path: str) -> dict[str, ModelLimits]:
    limits: dict[str, ModelLimits] = {}
    try:
        with open(config_path, "r", encoding="utf-8") as handle:
            config = yaml.safe_load(handle)
    except (OSError, yaml.YAMLError):
        return limits

    if not isinstance(config, dict):
        return limits

    for entry in config.get("model_list", []) or []:
        if not isinstance(entry, dict):
            continue
        name = entry.get("model_name")
        info = entry.get("model_info") or {}
        if not isinstance(name, str) or not isinstance(info, dict):
            continue
        limits[name] = ModelLimits(
            max_output_tokens=_positive_int(info.get("max_output_tokens")),
            context_length=_positive_int(
                info.get("context_length") or info.get("max_input_tokens")
            ),
        )
    return limits


def model_limits(
    limits: dict[str, ModelLimits], model: str | None
) -> ModelLimits | None:
    if not model:
        return None
    return limits.get(model)


def clamp_output_tokens(
    affordable: int, limits: "ModelLimits | None", input_tokens: int
) -> int:
    cap = affordable
    if limits is None:
        return cap
    if limits.max_output_tokens is not None:
        cap = min(cap, limits.max_output_tokens)
    if limits.context_length is not None:
        room = limits.context_length - max(input_tokens, 0)
        if room > 0:
            cap = min(cap, room)
    return cap


def _walk_content(content, acc: list[int]) -> None:
    if isinstance(content, str):
        acc[0] += len(content)
    elif isinstance(content, list):
        for part in content:
            _walk_content(part, acc)
    elif isinstance(content, dict):
        text = content.get("text")
        if isinstance(text, str):
            acc[0] += len(text)
        part_type = content.get("type")
        if (
            isinstance(part_type, str) and part_type in _IMAGE_PART_TYPES
        ) or "image_url" in content:
            acc[1] += 1
        nested = content.get("content")
        if nested is not None:
            _walk_content(nested, acc)


def estimate_input_tokens(data: dict) -> int:
    acc = [0, 0]

    messages = data.get("messages")
    if isinstance(messages, list):
        for message in messages:
            if isinstance(message, dict):
                _walk_content(message.get("content"), acc)

    prompt = data.get("prompt")
    if isinstance(prompt, str):
        acc[0] += len(prompt)

    responses_input = data.get("input")
    if responses_input is not None:
        _walk_content(responses_input, acc)

    text_tokens = math.ceil(acc[0] / CHARS_PER_TOKEN)
    return text_tokens + acc[1] * IMAGE_INPUT_TOKENS


def raw_budget_usd(balance_usd: float, credit_markup: float) -> float:
    markup = credit_markup if credit_markup and credit_markup > 0 else 1.0
    return balance_usd / markup


def plan_request_budget(
    balance_usd: float,
    input_tokens: int,
    prices: ModelPrices,
    credit_markup: float = 1.0,
) -> RequestBudget:
    if prices.input is None or prices.output is None:
        return RequestBudget(can_afford=False, max_output_tokens=None)

    budget = raw_budget_usd(balance_usd, credit_markup)
    input_cost = input_tokens * prices.input

    if prices.input > 0 and input_cost >= budget:
        return RequestBudget(can_afford=False, max_output_tokens=None)

    if prices.output <= 0:
        return RequestBudget(can_afford=True, max_output_tokens=None)

    affordable = math.floor(
        ((budget - input_cost) * OUTPUT_SAFETY_FACTOR) / prices.output
    )
    affordable = max(affordable, 0)

    if affordable < MIN_OUTPUT_TOKENS:
        return RequestBudget(can_afford=False, max_output_tokens=None)

    return RequestBudget(can_afford=True, max_output_tokens=affordable)


def usage_cost(
    prices: ModelPrices,
    prompt_tokens: int,
    completion_tokens: int,
    cached_tokens: int = 0,
) -> float | None:
    if prices.input is None or prices.output is None:
        return None

    prompt = max(prompt_tokens, 0)
    completion = max(completion_tokens, 0)
    cached = min(max(cached_tokens, 0), prompt)
    uncached = prompt - cached

    cache_read_rate = (
        prices.cache_read if prices.cache_read is not None else prices.input
    )

    return (
        uncached * prices.input + cached * cache_read_rate + completion * prices.output
    )


def running_cost(input_cost: float, output_chars: int, output_cost: float) -> float:
    estimated_output_tokens = output_chars / CHARS_PER_TOKEN
    return input_cost + estimated_output_tokens * output_cost
