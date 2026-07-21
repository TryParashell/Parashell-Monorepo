from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

STARTUP = Path(__file__).resolve().parents[1] / "startup.py"
VALID_MODEL = {
    "id": "test/valid",
    "name": "Valid",
    "pricing": {"prompt": "0.1", "completion": "0.2"},
}


def load_startup(monkeypatch, tmp_path, models, env=True):
    if env:
        monkeypatch.setenv("OPENROUTER_API_KEY", "key")

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"data": models}

    class HTTPError(Exception):
        def __init__(self):
            self.response = type("Resp", (), {"status_code": 500})()

    exceptions = type(
        "Exceptions",
        (),
        {
            "HTTPError": HTTPError,
            "ConnectionError": ConnectionError,
            "Timeout": TimeoutError,
        },
    )
    requests = type(
        "Requests",
        (),
        {"get": lambda self, *args, **kwargs: Response(), "exceptions": exceptions},
    )()
    monkeypatch.setitem(sys.modules, "requests", requests)
    written = {}

    def fake_open(path, mode="r", *args, **kwargs):
        written["path"] = path
        return (tmp_path / "generated_config.yaml").open(mode, *args, **kwargs)

    monkeypatch.setattr("builtins.open", fake_open)
    name = f"startup_under_test_{len(sys.modules)}"
    spec = importlib.util.spec_from_file_location(name, STARTUP)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, written, tmp_path / "generated_config.yaml"


@pytest.mark.parametrize(
    "params,expected",
    [
        ([], (False, False, False, False, [])),
        (
            ["reasoning_effort"],
            (
                True,
                True,
                False,
                False,
                ["minimal", "low", "medium", "high", "xhigh", "max"],
            ),
        ),
        (
            ["reasoning"],
            (
                True,
                True,
                True,
                False,
                ["minimal", "low", "medium", "high", "xhigh", "max"],
            ),
        ),
        (["verbosity"], (False, False, False, True, [])),
        (
            ["reasoning", "verbosity"],
            (
                True,
                True,
                True,
                True,
                ["minimal", "low", "medium", "high", "xhigh", "max"],
            ),
        ),
    ],
)
def test_derive_reasoning_capabilities(monkeypatch, tmp_path, params, expected):
    module, _, _ = load_startup(monkeypatch, tmp_path, [VALID_MODEL])
    result = module.derive_reasoning_capabilities(params)
    assert (
        result["supported"],
        result["effort_supported"],
        result["max_tokens_supported"],
        result["verbosity_supported"],
        result["effort_levels"],
    ) == expected


@pytest.mark.parametrize(
    "value,expected",
    [
        (None, None),
        ("", None),
        ("abc", None),
        (-1, None),
        ("0", 0.0),
        ("0.25", 0.25),
        (2, 2.0),
    ],
)
def test_parse_price(monkeypatch, tmp_path, value, expected):
    module, _, _ = load_startup(monkeypatch, tmp_path, [VALID_MODEL])
    assert module.parse_price(value) == expected


@pytest.mark.parametrize("model_id", ["provider/model", "another.model-1", "x:y"])
def test_fetch_openrouter_models_builds_litellm_entry(monkeypatch, tmp_path, model_id):
    module, written, config_path = load_startup(
        monkeypatch,
        tmp_path,
        [
            {
                "id": model_id,
                "name": "Model",
                "canonical_slug": "slug",
                "supported_parameters": ["reasoning", "verbosity"],
                "top_provider": {"max_completion_tokens": 99},
                "pricing": {
                    "prompt": "0.1",
                    "completion": "0.2",
                    "input_cache_read": "0.03",
                    "input_cache_write": "0.04",
                },
                "context_length": 2048,
            }
        ],
    )
    entry = module.model_list[0]
    assert entry["model_name"] == model_id
    assert entry["litellm_params"]["model"] == f"openrouter/{model_id}"
    assert entry["litellm_params"]["input_cost_per_token"] == 0.1
    assert entry["model_info"]["supports_reasoning"] is True
    assert written["path"] == "/app/generated_config.yaml"
    assert config_path.exists()


@pytest.mark.parametrize(
    "bad_id", ["openrouter/auto", "anthropic/claude~beta", "~alias"]
)
def test_fetch_openrouter_models_filters_aliases(monkeypatch, tmp_path, bad_id):
    with pytest.raises(SystemExit):
        load_startup(monkeypatch, tmp_path, [{"id": bad_id, "name": "Bad"}])


def test_missing_openrouter_key_exits(monkeypatch, tmp_path):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        load_startup(monkeypatch, tmp_path, [], env=False)
