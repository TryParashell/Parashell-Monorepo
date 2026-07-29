import asyncio
import logging
import os
import time
from collections import OrderedDict

import httpx

_logger = logging.getLogger("parashell.billing")

_GENERATION_URL = "https://openrouter.ai/api/v1/generation"
_REQUEST_TIMEOUT_SECONDS = 3.0
_TOTAL_DEADLINE_SECONDS = 6.0
_RETRY_BACKOFF_SECONDS = 0.4
_CACHE_MAX_ENTRIES = 512

_cost_cache: "OrderedDict[str, float]" = OrderedDict()


def _cache_get(generation_id: str) -> float | None:
    cost = _cost_cache.get(generation_id)
    if cost is not None:
        _cost_cache.move_to_end(generation_id)
    return cost


def _cache_put(generation_id: str, cost: float) -> None:
    _cost_cache[generation_id] = cost
    _cost_cache.move_to_end(generation_id)
    while len(_cost_cache) > _CACHE_MAX_ENTRIES:
        _cost_cache.popitem(last=False)


def _api_key() -> str:
    return (os.environ.get("OPENROUTER_API_KEY", "") or "").strip()


def _positive_float(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if value <= 0:
        return None
    return float(value)


def _generation_total_cost(data: dict) -> float | None:
    charged = _positive_float(data.get("total_cost"))
    upstream = _positive_float(data.get("upstream_inference_cost"))
    if charged is None and upstream is None:
        return None
    return (charged or 0.0) + (upstream or 0.0)


async def generation_cost(generation_id: str | None) -> float | None:
    if not generation_id:
        return None
    cached = _cache_get(generation_id)
    if cached is not None:
        return cached
    api_key = _api_key()
    if not api_key:
        _logger.error(
            "openrouter generation lookup skipped for %s: OPENROUTER_API_KEY is unset",
            generation_id,
        )
        return None

    headers = {"Authorization": f"Bearer {api_key}"}
    deadline = time.monotonic() + _TOTAL_DEADLINE_SECONDS
    attempt = 0

    while True:
        attempt += 1
        try:
            async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
                response = await client.get(
                    _GENERATION_URL,
                    params={"id": generation_id},
                    headers=headers,
                )
        except httpx.HTTPError as exc:
            _logger.warning(
                "openrouter generation lookup attempt %s failed for %s: %s: %s",
                attempt,
                generation_id,
                type(exc).__name__,
                exc,
            )
        else:
            retriable, cost = _handle_response(response, generation_id, attempt)
            if cost is not None:
                _cache_put(generation_id, cost)
                return cost
            if not retriable:
                return None

        remaining = deadline - time.monotonic()
        if remaining <= _RETRY_BACKOFF_SECONDS:
            break
        await asyncio.sleep(min(_RETRY_BACKOFF_SECONDS * attempt, remaining))

    _logger.error(
        "openrouter generation lookup gave up after %s attempts for %s; "
        "no cost resolved",
        attempt,
        generation_id,
    )
    return None


def _handle_response(
    response: httpx.Response, generation_id: str, attempt: int
) -> tuple[bool, float | None]:
    if response.status_code == 200:
        try:
            payload = response.json()
        except ValueError:
            payload = None
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict):
            _logger.warning(
                "openrouter generation lookup returned an unexpected body for %s: %s",
                generation_id,
                response.text[:256],
            )
            return True, None
        cost = _generation_total_cost(data)
        if cost is not None:
            return True, cost
        _logger.warning(
            "openrouter generation %s reports no positive cost yet (attempt %s, "
            "total_cost=%r, upstream_inference_cost=%r)",
            generation_id,
            attempt,
            data.get("total_cost"),
            data.get("upstream_inference_cost"),
        )
        return True, None

    if response.status_code == 404:
        _logger.warning(
            "openrouter generation %s is not queryable yet (attempt %s)",
            generation_id,
            attempt,
        )
        return True, None

    if response.status_code < 500:
        _logger.error(
            "openrouter generation lookup rejected with %s for %s: %s",
            response.status_code,
            generation_id,
            response.text[:256],
        )
        return False, None

    _logger.warning(
        "openrouter generation lookup attempt %s got %s for %s",
        attempt,
        response.status_code,
        generation_id,
    )
    return True, None
