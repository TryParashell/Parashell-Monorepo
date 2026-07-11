import math
from dataclasses import dataclass

import yaml

CHARS_PER_TOKEN = 4.0
OUTPUT_SAFETY_FACTOR = 0.95
MIN_OUTPUT_TOKENS = 16


@dataclass(frozen=True)
class ModelPrices:
    input: float
    output: float


@dataclass(frozen=True)
class RequestBudget:
    can_afford: bool
    max_output_tokens: int | None


def load_price_map(config_path: str) -> dict[str, ModelPrices]:
    prices: dict[str, ModelPrices] = {}
    try:
        with open(config_path, "r", encoding="utf-8") as handle:
            config = yaml.safe_load(handle) or {}
    except (OSError, yaml.YAMLError):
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
        prices[name] = ModelPrices(
            input=float(input_cost) if isinstance(input_cost, (int, float)) else 0.0,
            output=float(output_cost) if isinstance(output_cost, (int, float)) else 0.0,
        )
    return prices


def model_prices(prices: dict[str, ModelPrices], model: str | None) -> ModelPrices:
    if not model:
        return ModelPrices(input=0.0, output=0.0)
    return prices.get(model, ModelPrices(input=0.0, output=0.0))


def estimate_input_tokens(data: dict) -> int:
    total_chars = 0
    messages = data.get("messages")
    if isinstance(messages, list):
        for message in messages:
            if not isinstance(message, dict):
                continue
            content = message.get("content")
            if isinstance(content, str):
                total_chars += len(content)
            elif isinstance(content, list):
                for part in content:
                    if isinstance(part, dict):
                        text = part.get("text")
                        if isinstance(text, str):
                            total_chars += len(text)
    prompt = data.get("prompt")
    if isinstance(prompt, str):
        total_chars += len(prompt)
    return math.ceil(total_chars / CHARS_PER_TOKEN)


def raw_budget_usd(balance_usd: float, credit_markup: float) -> float:
    markup = credit_markup if credit_markup and credit_markup > 0 else 1.0
    return balance_usd / markup


def plan_request_budget(
    balance_usd: float,
    input_tokens: int,
    prices: ModelPrices,
    credit_markup: float = 1.0,
) -> RequestBudget:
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


def running_cost(input_cost: float, output_chars: int, output_cost: float) -> float:
    estimated_output_tokens = output_chars / CHARS_PER_TOKEN
    return input_cost + estimated_output_tokens * output_cost
