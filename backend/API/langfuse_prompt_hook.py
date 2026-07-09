import os
from typing import Optional
from litellm.integrations.custom_logger import CustomLogger
from litellm.proxy._types import UserAPIKeyAuth
from litellm.caching.caching import DualCache


def _get_langfuse_client():
    import langfuse
    from langfuse import Langfuse
    from packaging.version import Version

    public_key = os.environ.get("LANGFUSE_PUBLIC_KEY")
    secret_key = os.environ.get("LANGFUSE_SECRET_KEY")
    host = os.environ.get("LANGFUSE_HOST", "https://us.cloud.langfuse.com")

    params = {
        "public_key": public_key,
        "secret_key": secret_key,
        "host": host,
        "flush_interval": 1,
    }
    if Version(langfuse.version.__version__) >= Version("2.6.0"):
        params["sdk_integration"] = "litellm"

    return Langfuse(**params)


_langfuse_client = None


def _client():
    global _langfuse_client
    if _langfuse_client is None:
        _langfuse_client = _get_langfuse_client()
    return _langfuse_client


class LangfusePromptHook(CustomLogger):
    @staticmethod
    def _tag_langfuse_user(user_api_key_dict: UserAPIKeyAuth, data: dict) -> None:
        user_id = user_api_key_dict.user_id or user_api_key_dict.end_user_id
        if not user_id:
            return

        metadata = data.get("metadata")
        if not isinstance(metadata, dict):
            metadata = {}
            data["metadata"] = metadata
        metadata["trace_user_id"] = user_id

        litellm_metadata = data.get("litellm_metadata")
        if isinstance(litellm_metadata, dict):
            litellm_metadata["trace_user_id"] = user_id

        data.setdefault("user", user_id)

    async def async_pre_call_hook(
        self,
        user_api_key_dict: UserAPIKeyAuth,
        cache: DualCache,
        data: dict,
        call_type: str,
    ):
        self._tag_langfuse_user(user_api_key_dict, data)

        prompt_id: Optional[str] = data.get("prompt_id")
        if not prompt_id:
            return data

        prompt_variables: Optional[dict] = data.get("prompt_variables") or {}
        prompt_version: Optional[int] = data.get("prompt_version")
        prompt_label: Optional[str] = data.get("prompt_label")

        try:
            client = _client()
            fetch_kwargs = {}
            if prompt_version is not None:
                fetch_kwargs["version"] = prompt_version
            if prompt_label is not None:
                fetch_kwargs["label"] = prompt_label

            prompt_client = client.get_prompt(prompt_id, **fetch_kwargs)
            compiled = prompt_client.compile(**prompt_variables)

            if isinstance(compiled, str):
                injected_messages = [{"role": "system", "content": compiled}]
            else:
                injected_messages = list(compiled)

            existing = data.get("messages") or []
            non_system = [m for m in existing if m.get("role") != "system"]
            data["messages"] = injected_messages + non_system

        except Exception as e:
            from litellm._logging import verbose_logger

            verbose_logger.error(f"LFPH: failed to fetch prompt '{prompt_id}'")

        return data


langfuse_prompt_hook_instance = LangfusePromptHook()
