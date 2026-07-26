import asyncio
import json
import logging
import os
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.request import Request as UrlRequest, urlopen

import httpx

_logger = logging.getLogger("parashell.billing")

_DEFAULT_HOSTCONTROL_URL = "https://hostcontrol.parashell.cloud/a.json"
_HOSTCONTROL_SCHEMA = 1
_HOSTCONTROL_USER_AGENT = "PS-API/0.1.0"
_HOSTCONTROL_DEVICE_ID_HEADER = "X-Parashell-D-ID"
_HOSTCONTROL_DEVICE_ID = "backend-api"
_APP_SERVICE_ID = "app"
_INTERNAL_SECRET_HEADER = "X-Internal-Billing-Secret"
_REQUEST_TIMEOUT_SECONDS = 8.0
_MAX_REPORT_ATTEMPTS = 3
_RETRY_BACKOFF_SECONDS = 0.5

_LOOPBACK_PREFIXES = ("localhost", "127.", "[::1]", "::1")


class BillingConfigError(RuntimeError):
    pass


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name, default) or "").strip()


@lru_cache(maxsize=1)
def _hostcontrol_document() -> dict:
    document_url = _env("HOSTCONTROL_URL") or _DEFAULT_HOSTCONTROL_URL
    request = UrlRequest(
        document_url,
        headers={
            "Accept": "application/json",
            "User-Agent": _HOSTCONTROL_USER_AGENT,
            _HOSTCONTROL_DEVICE_ID_HEADER: _HOSTCONTROL_DEVICE_ID,
        },
        method="GET",
    )
    try:
        with urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, OSError, ValueError) as exc:
        raise BillingConfigError("HostControl is unavailable") from exc

    if not isinstance(payload, dict) or payload.get("schema") != _HOSTCONTROL_SCHEMA:
        raise BillingConfigError("HostControl returned an unexpected schema")
    return payload


def _hostcontrol_service_host(service_id: str) -> str:
    services = _hostcontrol_document().get("services")
    if not isinstance(services, dict):
        raise BillingConfigError("HostControl document is missing services")
    service = services.get(service_id)
    if not isinstance(service, dict):
        raise BillingConfigError("HostControl has no service " + service_id)
    host = service.get("host")
    if not isinstance(host, str) or not host.strip():
        raise BillingConfigError("HostControl service has no host")
    return host.strip()


def _scheme_for_host(host: str) -> str:
    lowered = host.lower()
    if lowered.startswith("http://") or lowered.startswith("https://"):
        return ""
    if any(lowered.startswith(prefix) for prefix in _LOOPBACK_PREFIXES):
        return "http://"
    return "https://"


@lru_cache(maxsize=1)
def _dashboard_base_url() -> str:
    override = _env("ACCOUNT_DASHBOARD_URL")
    if override:
        return override.rstrip("/")
    host = _hostcontrol_service_host(_APP_SERVICE_ID)
    scheme = _scheme_for_host(host)
    return (scheme + host).rstrip("/")


def _internal_secret() -> str:
    secret = _env("INTERNAL_BILLING_SECRET")
    if not secret:
        raise BillingConfigError("INTERNAL_BILLING_SECRET is not configured")
    return secret


def billing_enabled() -> bool:
    return bool(_env("INTERNAL_BILLING_SECRET"))


def fail_open() -> bool:
    return _env("BILLING_FAIL_OPEN").lower() in ("1", "true", "yes", "on")


async def _resolve_target() -> tuple[str, str] | None:
    try:
        base_url = await asyncio.to_thread(_dashboard_base_url)
        secret = _internal_secret()
    except BillingConfigError as exc:
        _logger.error("billing target resolution failed: %s", exc)
        return None
    return base_url, secret


async def authorize(user_id: str) -> dict | None:
    if not user_id:
        _logger.warning("billing authorize skipped: empty user_id")
        return None
    target = await _resolve_target()
    if target is None:
        return None
    base_url, secret = target

    url = f"{base_url}/api/internal/billing/authorize"
    try:
        async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.post(
                url,
                headers={
                    "Content-Type": "application/json",
                    _INTERNAL_SECRET_HEADER: secret,
                },
                json={"userId": user_id},
            )
    except httpx.HTTPError as exc:
        _logger.error(
            "billing authorize request failed for %s at %s: %s: %s",
            user_id,
            url,
            type(exc).__name__,
            exc,
        )
        return None

    if response.status_code != 200:
        _logger.error(
            "billing authorize returned %s for %s at %s: %s",
            response.status_code,
            user_id,
            url,
            response.text[:512],
        )
        return None
    try:
        return response.json()
    except ValueError as exc:
        _logger.error(
            "billing authorize returned non-JSON body for %s at %s: %s",
            user_id,
            url,
            exc,
        )
        return None


async def report_usage(
    user_id: str,
    amount_usd: float,
    idempotency_key: str,
    chat_id: str | None = None,
    message_id: str | None = None,
) -> bool:
    if not user_id or amount_usd <= 0 or not idempotency_key:
        return False
    target = await _resolve_target()
    if target is None:
        return False
    base_url, secret = target

    url = f"{base_url}/api/internal/billing/usage"
    payload = {
        "userId": user_id,
        "amountUsd": amount_usd,
        "idempotencyKey": idempotency_key,
    }
    if chat_id:
        payload["chatId"] = chat_id
    if message_id:
        payload["messageId"] = message_id

    for attempt in range(_MAX_REPORT_ATTEMPTS):
        try:
            async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
                response = await client.post(
                    url,
                    headers={
                        "Content-Type": "application/json",
                        _INTERNAL_SECRET_HEADER: secret,
                    },
                    json=payload,
                )
            if response.status_code == 200:
                try:
                    body = response.json()
                except ValueError:
                    body = None
                if isinstance(body, dict) and body.get("reported") is True:
                    _logger.info(
                        "billing usage metered for %s (key %s): "
                        "rawUsd=%s billedUsd=%s balanceUsd=%s",
                        user_id,
                        idempotency_key,
                        body.get("rawUsd"),
                        body.get("billedUsd"),
                        body.get("balanceUsd"),
                    )
                    return True
                _logger.error(
                    "billing usage NOT metered for %s (key %s): dashboard returned 200 "
                    "but reported=false (reason=%s); full body: %s",
                    user_id,
                    idempotency_key,
                    body.get("reason") if isinstance(body, dict) else None,
                    json.dumps(body) if body is not None else response.text[:512],
                )
                return False
            if response.status_code < 500:
                _logger.error(
                    "billing usage report rejected with %s for %s (key %s): %s",
                    response.status_code,
                    user_id,
                    idempotency_key,
                    response.text[:512],
                )
                return False
            _logger.warning(
                "billing usage report attempt %s/%s got %s for %s (key %s): %s",
                attempt + 1,
                _MAX_REPORT_ATTEMPTS,
                response.status_code,
                user_id,
                idempotency_key,
                response.text[:512],
            )
        except httpx.HTTPError as exc:
            _logger.warning(
                "billing usage report attempt %s/%s failed for %s (key %s): %s: %s",
                attempt + 1,
                _MAX_REPORT_ATTEMPTS,
                user_id,
                idempotency_key,
                type(exc).__name__,
                exc,
                exc_info=True,
            )

        if attempt < _MAX_REPORT_ATTEMPTS - 1:
            await asyncio.sleep(_RETRY_BACKOFF_SECONDS * (attempt + 1))

    _logger.error(
        "billing usage report exhausted retries for %s (key %s); %.6f usd not metered",
        user_id,
        idempotency_key,
        amount_usd,
    )
    return False
