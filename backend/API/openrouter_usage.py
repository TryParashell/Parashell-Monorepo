import asyncio
import logging
import os

import httpx

_logger = logging.getLogger("parashell.billing")

_GENERATION_URL = "https://openrouter.ai/api/v1/generation"
_REQUEST_TIMEOUT_SECONDS = 5.0
_MAX_ATTEMPTS = 3
_RETRY_BACKOFF_SECONDS = 0.4


def _positive_float(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if value <= 0:
        return None
    return float(value)


def total_spend_usd(data: dict) -> float | None:
    if not isinstance(data, dict):
        return None
    charged = _positive_float(data.get("total_cost"))
    if charged is None:
        charged = _positive_float(data.get("usage"))
    upstream = (
        _positive_float(data.get("upstream_inference_cost"))
        if data.get("is_byok") is True
        else None
    )
    if charged is None and upstream is None:
        return None
    return (charged or 0.0) + (upstream or 0.0)


def _api_key() -> str:
    return (os.environ.get("OPENROUTER_API_KEY", "") or "").strip()


async def fetch_generation_cost(generation_id: str) -> float | None:
    if not generation_id:
        return None
    api_key = _api_key()
    if not api_key:
        _logger.warning(
            "openrouter generation lookup skipped: OPENROUTER_API_KEY is not set"
        )
        return None

    headers = {"Authorization": f"Bearer {api_key}"}
    params = {"id": generation_id}

    for attempt in range(_MAX_ATTEMPTS):
        try:
            async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
                response = await client.get(
                    _GENERATION_URL, headers=headers, params=params
                )
            if response.status_code == 200:
                try:
                    body = response.json()
                except ValueError:
                    body = None
                data = body.get("data") if isinstance(body, dict) else None
                cost = total_spend_usd(data) if isinstance(data, dict) else None
                if cost is not None:
                    return cost
                _logger.warning(
                    "openrouter generation %s returned no usable cost", generation_id
                )
            elif response.status_code == 404:
                _logger.info(
                    "openrouter generation %s not ready (attempt %s/%s)",
                    generation_id,
                    attempt + 1,
                    _MAX_ATTEMPTS,
                )
            elif response.status_code < 500:
                _logger.error(
                    "openrouter generation lookup rejected with %s for %s: %s",
                    response.status_code,
                    generation_id,
                    response.text[:256],
                )
                return None
            else:
                _logger.warning(
                    "openrouter generation lookup got %s for %s (attempt %s/%s)",
                    response.status_code,
                    generation_id,
                    attempt + 1,
                    _MAX_ATTEMPTS,
                )
        except httpx.HTTPError as exc:
            _logger.warning(
                "openrouter generation lookup failed for %s (attempt %s/%s): %s: %s",
                generation_id,
                attempt + 1,
                _MAX_ATTEMPTS,
                type(exc).__name__,
                exc,
            )

        if attempt < _MAX_ATTEMPTS - 1:
            await asyncio.sleep(_RETRY_BACKOFF_SECONDS * (attempt + 1))

    _logger.error(
        "openrouter generation lookup exhausted retries for %s", generation_id
    )
    return None
