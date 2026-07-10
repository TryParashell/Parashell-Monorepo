from __future__ import annotations

import asyncio

import pytest


def test_prompt_hook_returns_data_without_prompt_id(langfuse_prompt_hook):
    data = {"messages": [{"role": "user", "content": "hi"}]}
    result = asyncio.run(langfuse_prompt_hook.LangfusePromptHook().async_pre_call_hook(None, None, data, "completion"))
    assert result is data


@pytest.mark.parametrize("compiled,expected", [
    ("system", [{"role": "system", "content": "system"}, {"role": "user", "content": "hi"}]),
    ([{"role": "system", "content": "a"}], [{"role": "system", "content": "a"}, {"role": "user", "content": "hi"}]),
])
def test_prompt_hook_injects_compiled_prompt(langfuse_prompt_hook, monkeypatch, compiled, expected):
    class Prompt:
        def compile(self, **kwargs):
            assert kwargs == {"name": "Ada"}
            return compiled
    class Client:
        def get_prompt(self, prompt_id, **kwargs):
            assert prompt_id == "p1"
            assert kwargs == {"version": 2, "label": "prod"}
            return Prompt()
    monkeypatch.setattr(langfuse_prompt_hook, "_client", lambda: Client())
    data = {"prompt_id": "p1", "prompt_variables": {"name": "Ada"}, "prompt_version": 2, "prompt_label": "prod", "messages": [{"role": "system", "content": "old"}, {"role": "user", "content": "hi"}]}
    result = asyncio.run(langfuse_prompt_hook.LangfusePromptHook().async_pre_call_hook(None, None, data, "completion"))
    assert result["messages"] == expected


def test_prompt_hook_preserves_data_on_client_error(langfuse_prompt_hook, monkeypatch):
    monkeypatch.setattr(langfuse_prompt_hook, "_client", lambda: (_ for _ in ()).throw(RuntimeError("down")))
    data = {"prompt_id": "p1", "messages": [{"role": "user", "content": "hi"}]}
    result = asyncio.run(langfuse_prompt_hook.LangfusePromptHook().async_pre_call_hook(None, None, data, "completion"))
    assert result is data
