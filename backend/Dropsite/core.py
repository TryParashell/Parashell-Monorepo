from __future__ import annotations

import json
import re
import time
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlparse
from urllib.request import Request as UrlRequest, urlopen

from pydantic import BaseModel

_GITHUB_API_BASE = "https://api.github.com"
_HTTP_TIMEOUT = 15
_USER_AGENT = "PS-Dropsite/0.1.0"

_SEMVER_RE = re.compile(
    r"\A(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)"
    r"(?:\.(?P<patch>0|[1-9]\d*))?(?:\.(?P<build>0|[1-9]\d*))?"
    r"(?:-(?P<prerelease>[0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?\Z"
)
_WINDOWS_INSTALLER_RE = re.compile(
    r"\AParashell_(?P<version>\d+\.\d+\.\d+)-Windows-"
    r"(?:x86_64|amd64)-installer(?:-(?P<build>\d+))?\.exe\Z",
    re.IGNORECASE,
)
_GITHUB_DOWNLOAD_HOST = "github.com"


class DropsiteError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class ReleaseVersion(BaseModel):
    major: int
    minor: int
    patch: int
    build: int | None
    prerelease: str | None

    def as_tuple(self) -> tuple[int, int, int]:
        return (self.major, self.minor, self.patch)

    def normalized(self) -> str:
        base = f"{self.major}.{self.minor}.{self.patch}"
        if self.build is None:
            return base
        return f"{base}.{self.build}"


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
    installer_build: int
    prerelease: bool
    tag: str
    name: str
    notes: str
    published_at: str | None
    html_url: str
    download_url: str
    checksum_url: str
    asset_name: str
    asset_size: int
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
    match = _SEMVER_RE.fullmatch(cleaned)
    if match is None:
        raise DropsiteError(422, "version is not a recognizable semantic version")
    patch = match.group("patch")
    build = match.group("build")
    return ReleaseVersion(
        major=int(match.group("major")),
        minor=int(match.group("minor")),
        patch=int(patch) if patch is not None else 0,
        build=int(build) if build is not None else None,
        prerelease=match.group("prerelease") or None,
    )


def _is_github_download_url(value: str, expected_name: str) -> bool:
    parsed = urlparse(value)
    return (
        parsed.scheme == "https"
        and parsed.hostname == _GITHUB_DOWNLOAD_HOST
        and unquote(parsed.path.rsplit("/", 1)[-1]) == expected_name
        and not parsed.username
        and not parsed.password
        and not parsed.query
        and not parsed.fragment
    )


def _select_download(
    document: dict, version: ReleaseVersion
) -> tuple[str, str, int, int, str]:
    assets = document.get("assets")
    if not isinstance(assets, list):
        raise DropsiteError(502, "GitHub release has no asset list")

    candidates: list[tuple[int, dict]] = []
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        name = asset.get("name")
        url = asset.get("browser_download_url")
        size = asset.get("size")
        if not isinstance(name, str) or not isinstance(url, str):
            continue
        match = _WINDOWS_INSTALLER_RE.fullmatch(name)
        if match is None or match.group("version") != version.normalized():
            continue
        if not _is_github_download_url(url, name):
            raise DropsiteError(502, "Windows installer URL is not trusted")
        if type(size) is not int or size <= 0:
            raise DropsiteError(502, "Windows installer size is missing or invalid")
        build_text = match.group("build")
        candidates.append((int(build_text) if build_text else 1, asset))

    if not candidates:
        raise DropsiteError(502, "release has no exact Windows x86-64 installer")
    candidates.sort(key=lambda item: item[0], reverse=True)
    installer_build, chosen = candidates[0]
    if len(candidates) > 1 and candidates[1][0] == installer_build:
        raise DropsiteError(502, "release has duplicate Windows installer assets")

    checksum_name = chosen["name"] + "-SHA256.txt"
    checksum_urls = [
        asset.get("browser_download_url")
        for asset in assets
        if isinstance(asset, dict) and asset.get("name") == checksum_name
    ]
    if len(checksum_urls) != 1 or not isinstance(checksum_urls[0], str):
        raise DropsiteError(502, "release is missing the Windows installer checksum")
    checksum_url = checksum_urls[0]
    if not _is_github_download_url(checksum_url, checksum_name):
        raise DropsiteError(502, "Windows installer checksum URL is not trusted")

    return (
        chosen["browser_download_url"],
        chosen["name"],
        chosen["size"],
        installer_build,
        checksum_url,
    )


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
    (
        download_url,
        asset_name,
        asset_size,
        installer_build,
        checksum_url,
    ) = _select_download(document, version)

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
        installer_build=installer_build,
        prerelease=bool(prerelease),
        tag=tag.strip(),
        name=name.strip() if isinstance(name, str) and name.strip() else tag.strip(),
        notes=notes if isinstance(notes, str) else "",
        published_at=published_at if isinstance(published_at, str) else None,
        html_url=html_url if isinstance(html_url, str) and html_url else download_url,
        download_url=download_url,
        checksum_url=checksum_url,
        asset_name=asset_name,
        asset_size=asset_size,
        assets=_collect_assets(document),
    )


def is_update_available(current: ReleaseVersion, latest: ReleaseInfo) -> bool:
    latest_version = (latest.major, latest.minor, latest.patch)
    if latest_version != current.as_tuple():
        return latest_version > current.as_tuple()
    if current.build is None:
        return False
    return latest.installer_build > current.build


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
        with self._lock:
            now = time.monotonic()
            if self._value is not None and now < self._expires_at:
                return self._value
            info = loader()
            self._value = info
            self._expires_at = time.monotonic() + self._ttl
            return info

    def clear(self) -> None:
        with self._lock:
            self._value = None
            self._expires_at = 0.0
