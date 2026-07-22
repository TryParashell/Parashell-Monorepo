from __future__ import annotations

import json
import re
import time
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request as UrlRequest, urlopen

from pydantic import BaseModel

_GITHUB_API_BASE = "https://api.github.com"
_HTTP_TIMEOUT = 15
_USER_AGENT = "PS-Dropsite/0.1.0"

_SEMVER_RE = re.compile(
    r"(?P<major>\d+)\.(?P<minor>\d+)(?:\.(?P<patch>\d+))?(?:[.\-+](?P<rest>.+))?"
)
_WINDOWS_INSTALLER_RE = re.compile(
    r"(windows|win|x86_64|amd64).*(installer|setup)?.*\.exe$", re.IGNORECASE
)
_ASSET_EXTENSIONS = (".exe", ".msi")


class DropsiteError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class ReleaseVersion(BaseModel):
    major: int
    minor: int
    patch: int
    prerelease: str | None

    def as_tuple(self) -> tuple[int, int, int]:
        return (self.major, self.minor, self.patch)

    def normalized(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"


class ReleaseAsset(BaseModel):
    name: str
    download_url: str
    size: int | None
    content_type: str | None


class ReleaseInfo(BaseModel):
    version: str
    major: int
    minor: int
    patch: int
    prerelease: bool
    tag: str
    name: str
    notes: str
    published_at: str | None
    html_url: str
    download_url: str
    asset_name: str | None
    asset_size: int | None
    assets: list[ReleaseAsset]


class UpdateDecision(BaseModel):
    update_available: bool
    current_version: str
    latest: ReleaseInfo


def parse_version(value: str) -> ReleaseVersion:
    if not isinstance(value, str):
        raise DropsiteError(422, "version must be a string")
    cleaned = value.strip()
    if cleaned[:1] in ("v", "V"):
        cleaned = cleaned[1:]
    match = _SEMVER_RE.match(cleaned)
    if match is None:
        raise DropsiteError(422, "version is not a recognizable semantic version")
    patch = match.group("patch")
    return ReleaseVersion(
        major=int(match.group("major")),
        minor=int(match.group("minor")),
        patch=int(patch) if patch is not None else 0,
        prerelease=(match.group("rest") or None),
    )


def _select_download_url(document: dict) -> tuple[str, str | None, int | None]:
    assets = document.get("assets")
    fallback = document.get("html_url")
    if not isinstance(fallback, str) or not fallback:
        raise DropsiteError(502, "GitHub returned a release without an html_url")

    if isinstance(assets, list):
        exe_assets: list[dict] = []
        other_assets: list[dict] = []
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            name = asset.get("name")
            url = asset.get("browser_download_url")
            if not isinstance(name, str) or not isinstance(url, str) or not url:
                continue
            lowered = name.lower()
            if not lowered.endswith(_ASSET_EXTENSIONS):
                continue
            if _WINDOWS_INSTALLER_RE.search(name):
                exe_assets.append(asset)
            else:
                other_assets.append(asset)

        chosen = (
            exe_assets[0] if exe_assets else (other_assets[0] if other_assets else None)
        )
        if chosen is not None:
            size = chosen.get("size")
            return (
                chosen["browser_download_url"],
                chosen["name"],
                size if isinstance(size, int) else None,
            )

    return fallback, None, None


def _collect_assets(document: dict) -> list[ReleaseAsset]:
    assets = document.get("assets")
    if not isinstance(assets, list):
        return []
    collected: list[ReleaseAsset] = []
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        name = asset.get("name")
        url = asset.get("browser_download_url")
        if not isinstance(name, str) or not name:
            continue
        if not isinstance(url, str) or not url:
            continue
        size = asset.get("size")
        content_type = asset.get("content_type")
        collected.append(
            ReleaseAsset(
                name=name,
                download_url=url,
                size=size if isinstance(size, int) else None,
                content_type=(
                    content_type
                    if isinstance(content_type, str) and content_type
                    else None
                ),
            )
        )
    return collected


def build_release_info(document: dict) -> ReleaseInfo:
    if not isinstance(document, dict):
        raise DropsiteError(502, "GitHub returned an unexpected response")

    tag = document.get("tag_name")
    if not isinstance(tag, str) or not tag.strip():
        raise DropsiteError(502, "GitHub release is missing a tag")

    version = parse_version(tag)
    download_url, asset_name, asset_size = _select_download_url(document)

    name = document.get("name")
    notes = document.get("body")
    published_at = document.get("published_at")
    html_url = document.get("html_url")
    prerelease = document.get("prerelease")

    return ReleaseInfo(
        version=version.normalized(),
        major=version.major,
        minor=version.minor,
        patch=version.patch,
        prerelease=bool(prerelease),
        tag=tag.strip(),
        name=name.strip() if isinstance(name, str) and name.strip() else tag.strip(),
        notes=notes if isinstance(notes, str) else "",
        published_at=published_at if isinstance(published_at, str) else None,
        html_url=html_url if isinstance(html_url, str) and html_url else download_url,
        download_url=download_url,
        asset_name=asset_name,
        asset_size=asset_size,
        assets=_collect_assets(document),
    )


def is_update_available(current: ReleaseVersion, latest: ReleaseInfo) -> bool:
    latest_tuple = (latest.major, latest.minor, latest.patch)
    return latest_tuple > current.as_tuple()


def fetch_latest_release(repo: str, github_token: str | None) -> dict:
    owner, _, name = repo.partition("/")
    url = f"{_GITHUB_API_BASE}/repos/{quote(owner)}/{quote(name)}/releases/latest"
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": _USER_AGENT,
    }
    if github_token:
        headers["Authorization"] = "Bearer " + github_token

    request = UrlRequest(url, headers=headers, method="GET")
    try:
        with urlopen(request, timeout=_HTTP_TIMEOUT) as response:
            document = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code == 404:
            raise DropsiteError(
                502, "no published release was found for the configured repository"
            ) from exc
        if exc.code in (401, 403):
            raise DropsiteError(
                502, "Dropsite is not authorized to read GitHub releases"
            ) from exc
        raise DropsiteError(502, "GitHub rejected the release request") from exc
    except (URLError, OSError, ValueError) as exc:
        raise DropsiteError(502, "failed to reach GitHub") from exc

    if not isinstance(document, dict):
        raise DropsiteError(502, "GitHub returned an unexpected response")
    return document


class ReleaseCache:
    def __init__(self, ttl_seconds: float) -> None:
        self._ttl = ttl_seconds
        self._lock = Lock()
        self._value: ReleaseInfo | None = None
        self._expires_at = 0.0

    def get(self, loader) -> ReleaseInfo:
        now = time.monotonic()
        with self._lock:
            if self._value is not None and now < self._expires_at:
                return self._value
        info = loader()
        with self._lock:
            self._value = info
            self._expires_at = time.monotonic() + self._ttl
        return info

    def clear(self) -> None:
        with self._lock:
            self._value = None
            self._expires_at = 0.0
