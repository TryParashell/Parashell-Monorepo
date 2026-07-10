import importlib
import importlib.util
import json
import os
import sys
import types
from pathlib import Path

import pytest


_REQUIRED_RUNTIME_MODULES = ["fastapi", "httpx", "jwt", "langfuse", "pydantic"]
_REQUIRE_REAL_DEPS = os.environ.get("CORTEX_REQUIRE_REAL_DEPS") == "1"


def _missing_runtime_modules():
    missing = []
    for name in _REQUIRED_RUNTIME_MODULES:
        try:
            spec = importlib.util.find_spec(name)
        except ValueError:
            spec = None
        if spec is None:
            missing.append(name)
    return missing


def _ensure_real_runtime_dependencies_for_ci():
    missing = _missing_runtime_modules()
    if _REQUIRE_REAL_DEPS and missing:
        raise RuntimeError(
            "CORTEX_REQUIRE_REAL_DEPS=1 but these Cortex runtime dependencies "
            f"are not importable: {', '.join(missing)}"
        )
    return not missing


_HAS_REAL_RUNTIME_DEPS = _ensure_real_runtime_dependencies_for_ci()

CORTEX_DIR = Path(__file__).resolve().parents[1]
if str(CORTEX_DIR) not in sys.path:
    sys.path.insert(0, str(CORTEX_DIR))


class StubHTTPException(Exception):
    def __init__(self, status_code, detail=None, headers=None):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.headers = headers or {}


def _install_fastapi_stub():
    fastapi = types.ModuleType("fastapi")

    class FastAPI:
        def __init__(self, *args, **kwargs):
            self.routes = []
            self.state = types.SimpleNamespace()

        def get(self, path):
            def decorator(func):
                self.routes.append(("GET", path, func))
                return func

            return decorator

        def post(self, path):
            def decorator(func):
                self.routes.append(("POST", path, func))
                return func

            return decorator

        def add_api_route(self, path, endpoint, methods=None, include_in_schema=True):
            self.routes.append((tuple(methods or []), path, endpoint, include_in_schema))

    fastapi.FastAPI = FastAPI
    fastapi.HTTPException = StubHTTPException
    fastapi.Request = object

    concurrency = types.ModuleType("fastapi.concurrency")

    async def run_in_threadpool(func, *args, **kwargs):
        return func(*args, **kwargs)

    concurrency.run_in_threadpool = run_in_threadpool

    responses = types.ModuleType("fastapi.responses")

    class FileResponse:
        def __init__(self, path, media_type=None, headers=None):
            self.path = path
            self.media_type = media_type
            self.headers = headers or {}

    responses.FileResponse = FileResponse

    sys.modules.setdefault("fastapi", fastapi)
    sys.modules.setdefault("fastapi.concurrency", concurrency)
    sys.modules.setdefault("fastapi.responses", responses)


def _install_httpx_stub():
    httpx = types.ModuleType("httpx")

    class HTTPError(Exception):
        pass

    class Response:
        def __init__(self, status_code, json=None, content=None):
            self.status_code = status_code
            self._json = json
            self.content = content
            self.headers = {}

        def json(self):
            if self.content is not None:
                return json.loads(self.content.decode() if isinstance(self.content, bytes) else self.content)
            return self._json

    class MockRequest:
        def __init__(self, url, json_body=None, headers=None):
            self.url = url
            self.content = json.dumps(json_body).encode()
            self.headers = {k.lower(): v for k, v in (headers or {}).items()}

    class MockTransport:
        def __init__(self, handler):
            self.handler = handler

    class AsyncClient:
        def __init__(self, transport=None, timeout=None):
            self.transport = transport
            self.timeout = timeout
            self.closed = False

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            await self.aclose()

        async def post(self, url, json=None, headers=None):
            if self.transport is None:
                raise HTTPError("no transport configured")
            return await self.transport.handler(MockRequest(url, json, headers))

        async def aclose(self):
            self.closed = True

    httpx.HTTPError = HTTPError
    httpx.Response = Response
    httpx.MockTransport = MockTransport
    httpx.AsyncClient = AsyncClient
    sys.modules.setdefault("httpx", httpx)


def _install_jwt_stub():
    jwt = types.ModuleType("jwt")

    class InvalidTokenError(Exception):
        pass

    class PyJWKClientError(Exception):
        pass

    class PyJWKClient:
        def __init__(self, url):
            self.url = url

    def decode(*args, **kwargs):
        return {}

    jwt.InvalidTokenError = InvalidTokenError
    jwt.PyJWKClientError = PyJWKClientError
    jwt.PyJWKClient = PyJWKClient
    jwt.decode = decode
    sys.modules.setdefault("jwt", jwt)


def _install_langfuse_stub():
    langfuse = types.ModuleType("langfuse")

    class Client:
        def shutdown(self):
            pass

    langfuse.get_client = lambda: Client()
    sys.modules.setdefault("langfuse", langfuse)


def _install_pydantic_stub():
    pydantic = types.ModuleType("pydantic")

    class BaseModel:
        def __init__(self, **kwargs):
            for key, value in kwargs.items():
                setattr(self, key, value)

    def Field(*args, **kwargs):
        return None

    pydantic.BaseModel = BaseModel
    pydantic.Field = Field
    sys.modules.setdefault("pydantic", pydantic)


if not _HAS_REAL_RUNTIME_DEPS:
    _install_fastapi_stub()
    _install_httpx_stub()
    _install_jwt_stub()
    _install_langfuse_stub()
    _install_pydantic_stub()


@pytest.fixture
def fresh_main(monkeypatch):
    for name in ["main", "favicon"]:
        sys.modules.pop(name, None)
    return importlib.import_module("main")
