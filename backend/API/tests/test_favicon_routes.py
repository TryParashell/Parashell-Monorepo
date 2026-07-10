from __future__ import annotations

import importlib

import pytest
from fastapi import FastAPI, HTTPException


def test_favicon_response_missing_file_raises(monkeypatch, tmp_path):
    module = importlib.import_module("favicon_routes")
    monkeypatch.setattr(module, "_ASSET_DIR", tmp_path)
    with pytest.raises(HTTPException) as exc:
        module._favicon_response("missing.ico", "image/x-icon")
    assert exc.value.status_code == 404


@pytest.mark.parametrize("route_path,filename,media_type", [
    ("/favicon.ico", "favicon.ico", "image/x-icon"),
    ("/favicon.png", "favicon.png", "image/png"),
    ("/favicon.svg", "favicon.svg", "image/svg+xml"),
])
def test_favicon_response_for_existing_files(monkeypatch, tmp_path, route_path, filename, media_type):
    module = importlib.import_module("favicon_routes")
    (tmp_path / filename).write_text("icon")
    monkeypatch.setattr(module, "_ASSET_DIR", tmp_path)
    response = module._favicon_response(filename, media_type)
    assert response.media_type == media_type
    assert response.headers["cache-control"] == "public, max-age=86400"


def test_register_favicon_routes_is_idempotent(monkeypatch):
    module = importlib.import_module("favicon_routes")
    app = FastAPI()
    import litellm.proxy.proxy_server as proxy_server
    proxy_server.app = app
    module._INSTALLED = False
    module.register_favicon_routes()
    first_count = len(app.router.routes)
    module.register_favicon_routes()
    assert len(app.router.routes) == first_count
