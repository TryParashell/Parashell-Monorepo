import asyncio
import os
import time
from typing import Optional

import httpx
from litellm._logging import verbose_logger
from litellm.caching.caching import DualCache
from litellm.integrations.custom_logger import CustomLogger
from litellm.proxy._types import UserAPIKeyAuth

_METADATA_IDENTITY_URL = (
    "http://metadata.google.internal/computeMetadata/v1/"
    "instance/service-accounts/default/identity"
)


class EphemeralOffloadHook(CustomLogger):
    def __init__(self) -> None:
        self._endpoint = os.environ.get("EPHEMERAL_URL", "").strip().rstrip("/")
        self._min_chars = int(os.environ.get("EPHEMERAL_OFFLOAD_MIN_CHARS", "10000"))
        self._timeout = float(os.environ.get("EPHEMERAL_TIMEOUT_SECONDS", "30"))
        self._client: Optional[httpx.AsyncClient] = None
        self._client_lock = asyncio.Lock()
        self._token: Optional[str] = None
        self._token_expiry = 0.0
        self._token_lock = asyncio.Lock()

    def _enabled(self) -> bool:
        return bool(self._endpoint)

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            async with self._client_lock:
                if self._client is None:
                    self._client = httpx.AsyncClient(timeout=self._timeout)
        return self._client

    async def _identity_token(self) -> Optional[str]:
        now = time.time()
        if self._token and now < self._token_expiry:
            return self._token
        async with self._token_lock:
            if self._token and time.time() < self._token_expiry:
                return self._token
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    response = await client.get(
                        _METADATA_IDENTITY_URL,
                        params={"audience": self._endpoint, "format": "full"},
                        headers={"Metadata-Flavor": "Google"},
                    )
                    response.raise_for_status()
                    token = response.text.strip()
            except (httpx.HTTPError, ValueError) as exc:
                verbose_logger.warning(
                    f"EphemeralOffloadHook: identity token fetch failed: {exc}"
                )
                self._token = None
                self._token_expiry = 0.0
                return None
            self._token = token
            self._token_expiry = time.time() + 1800
            return token

    async def _offload(self, data_url: str) -> Optional[str]:
        client = await self._get_client()
        headers = {"Content-Type": "application/json"}
        token = await self._identity_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            response = await client.post(
                f"{self._endpoint}/offload",
                json={"data_url": data_url},
                headers=headers,
            )
            response.raise_for_status()
            body = response.json()
            url = body.get("url")
        except (httpx.HTTPError, ValueError) as exc:
            verbose_logger.warning(f"EphemeralOffloadHook: offload failed: {exc}")
            return None
        if not isinstance(url, str) or not url:
            verbose_logger.warning("EphemeralOffloadHook: offload returned no url")
            return None
        return url

    def _collect_candidates(self, messages: list) -> list:
        candidates = []
        for message in messages:
            if not isinstance(message, dict):
                continue
            content = message.get("content")
            if not isinstance(content, list):
                continue
            for part in content:
                if not isinstance(part, dict):
                    continue
                if part.get("type") != "image_url":
                    continue
                image_url = part.get("image_url")
                if not isinstance(image_url, dict):
                    continue
                url = image_url.get("url")
                if (
                    isinstance(url, str)
                    and url.startswith("data:")
                    and len(url) >= self._min_chars
                ):
                    candidates.append(image_url)
        return candidates

    async def async_pre_call_hook(
        self,
        user_api_key_dict: UserAPIKeyAuth,
        cache: DualCache,
        data: dict,
        call_type: str,
    ):
        if not self._enabled():
            return data

        messages = data.get("messages")
        if not isinstance(messages, list):
            return data

        candidates = self._collect_candidates(messages)
        if not candidates:
            return data

        results = await asyncio.gather(
            *(self._offload(image_url["url"]) for image_url in candidates),
            return_exceptions=True,
        )

        for image_url, result in zip(candidates, results):
            if isinstance(result, str) and result:
                image_url["url"] = result

        return data


ephemeral_offload_hook_instance = EphemeralOffloadHook()
