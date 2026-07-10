from __future__ import annotations

import importlib
import importlib.machinery
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Collection-time fallback stubs for minimal FastAPI/Starlette APIs used by tests.
if "fastapi" not in sys.modules:
    fastapi_stub = types.ModuleType("fastapi")
    fastapi_stub.__spec__ = importlib.machinery.ModuleSpec("fastapi", loader=None)
    class HTTPException(Exception):
        def __init__(self, status_code=500, detail=None):
            super().__init__(detail)
            self.status_code = status_code
            self.detail = detail
    class FastAPI:
        def __init__(self):
            self.router = types.SimpleNamespace(routes=[])
        def add_api_route(self, path, endpoint, methods=None, include_in_schema=True):
            self.router.routes.append(types.SimpleNamespace(path=path, endpoint=endpoint, methods=methods))
        def get(self, path):
            return lambda fn: fn
        def api_route(self, path, methods=None):
            return lambda fn: fn
        def on_event(self, event):
            return lambda fn: fn
    class Request: pass
    fastapi_stub.FastAPI = FastAPI
    fastapi_stub.HTTPException = HTTPException
    fastapi_stub.Request = Request
    responses_stub = types.ModuleType("fastapi.responses")
    responses_stub.__spec__ = importlib.machinery.ModuleSpec("fastapi.responses", loader=None)
    class Response:
        def __init__(self, content=None, status_code=200, headers=None, media_type=None, **kwargs):
            self.content = content
            self.status_code = status_code
            self.headers = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
            self.media_type = media_type
    class JSONResponse(Response):
        pass
    class StreamingResponse(Response):
        pass
    class FileResponse(Response):
        def __init__(self, path, media_type=None, headers=None, **kwargs):
            super().__init__(None, 200, headers, media_type)
            self.path = path
    responses_stub.Response = Response
    responses_stub.JSONResponse = JSONResponse
    responses_stub.StreamingResponse = StreamingResponse
    responses_stub.FileResponse = FileResponse
    starlette_pkg = types.ModuleType("starlette")
    starlette_pkg.__spec__ = importlib.machinery.ModuleSpec("starlette", loader=None)
    starlette_bg = types.ModuleType("starlette.background")
    starlette_bg.__spec__ = importlib.machinery.ModuleSpec("starlette.background", loader=None)
    starlette_bg.BackgroundTask = lambda fn: fn
    sys.modules["fastapi"] = fastapi_stub
    sys.modules["fastapi.responses"] = responses_stub
    sys.modules["starlette"] = starlette_pkg
    sys.modules["starlette.background"] = starlette_bg


class ProxyException(Exception):
    def __init__(self, message: str, type: str, param: str, code: int):
        super().__init__(message)
        self.message = message
        self.type = type
        self.param = param
        self.code = code


class UserAPIKeyAuth:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


class DualCache:
    pass


class CustomLogger:
    pass


@pytest.fixture(autouse=True)
def stub_optional_modules(monkeypatch):
    litellm = types.ModuleType("litellm")
    proxy = types.ModuleType("litellm.proxy")
    proxy_types = types.ModuleType("litellm.proxy._types")
    proxy_types.ProxyException = ProxyException
    proxy_types.UserAPIKeyAuth = UserAPIKeyAuth
    integrations = types.ModuleType("litellm.integrations")
    custom_logger = types.ModuleType("litellm.integrations.custom_logger")
    custom_logger.CustomLogger = CustomLogger
    caching_pkg = types.ModuleType("litellm.caching")
    caching = types.ModuleType("litellm.caching.caching")
    caching.DualCache = DualCache
    logging = types.ModuleType("litellm._logging")
    logging.verbose_logger = types.SimpleNamespace(error=lambda *args, **kwargs: None)
    proxy_server = types.ModuleType("litellm.proxy.proxy_server")
    proxy_server.app = None

    modules = {
        "litellm": litellm,
        "litellm.proxy": proxy,
        "litellm.proxy._types": proxy_types,
        "litellm.integrations": integrations,
        "litellm.integrations.custom_logger": custom_logger,
        "litellm.caching": caching_pkg,
        "litellm.caching.caching": caching,
        "litellm._logging": logging,
        "litellm.proxy.proxy_server": proxy_server,
    }
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    yield


@pytest.fixture
def custom_auth(monkeypatch):
    module = importlib.import_module("custom_auth")
    for fn in (module._hostcontrol_document, module._workos_client_id, module._jwks_client):
        if hasattr(fn, "cache_clear"):
            fn.cache_clear()
    yield module
    for fn in (module._hostcontrol_document, module._workos_client_id, module._jwks_client):
        if hasattr(fn, "cache_clear"):
            fn.cache_clear()


@pytest.fixture
def langfuse_prompt_hook():
    module = importlib.import_module("langfuse_prompt_hook")
    module._langfuse_client = None
    return module

@pytest.fixture
def proxy(monkeypatch):
    import importlib
    import types
    monkeypatch.setitem(sys.modules, "startup", types.ModuleType("startup"))
    module = importlib.import_module("bootstrap_proxy")
    module._litellm_process = None
    module._litellm_start_error = None
    return module
