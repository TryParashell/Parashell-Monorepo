from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse

_ASSET_DIR = Path(__file__).resolve().parent
_CACHE_HEADERS = {"Cache-Control": "public, max-age=86400"}
_FAVICONS = {
    "/favicon.ico": ("favicon.ico", "image/x-icon"),
    "/favicon.png": ("favicon.png", "image/png"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}
_INSTALLED = False


def _favicon_response(filename: str, media_type: str) -> FileResponse:
    path = _ASSET_DIR / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="favicon not found")
    return FileResponse(path, media_type=media_type, headers=_CACHE_HEADERS)


def register_favicon_routes() -> None:
    global _INSTALLED
    if _INSTALLED:
        return

    from litellm.proxy.proxy_server import app

    for route_path, (filename, media_type) in reversed(_FAVICONS.items()):
        async def endpoint(
            filename: str = filename, media_type: str = media_type
        ) -> FileResponse:
            return _favicon_response(filename, media_type)

        app.add_api_route(
            route_path,
            endpoint,
            methods=["GET", "HEAD"],
            include_in_schema=False,
        )
        app.router.routes.insert(0, app.router.routes.pop())

    _INSTALLED = True
