from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError, URLError
from xml.etree import ElementTree

import pytest
from fastapi.testclient import TestClient

DROPSITE_DIR = Path(__file__).resolve().parents[3] / "backend" / "Dropsite"
sys.path.insert(0, str(DROPSITE_DIR))

import core  # noqa: E402
import main  # noqa: E402


class BytesResponse:
    def __init__(self, payload: object):
        self.payload = payload

    def read(self) -> bytes:
        if isinstance(self.payload, bytes):
            return self.payload
        return json.dumps(self.payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def release_document(**overrides) -> dict:
    document = {
        "tag_name": "v2.3.4",
        "name": "Parashell 2.3.4",
        "body": "Release notes for 2.3.4",
        "published_at": "2026-07-20T12:00:00Z",
        "html_url": "https://github.com/owner/repo/releases/tag/v2.3.4",
        "prerelease": False,
        "assets": [
            {
                "name": "Parashell_2.3.4-Windows-x86_64-installer-1.exe",
                "browser_download_url": "https://github.com/download/Parashell_2.3.4-Windows-x86_64-installer-1.exe",
                "size": 123456,
            },
            {
                "name": "Parashell_2.3.4-Windows-x86_64-installer-1.exe-SHA256.txt",
                "browser_download_url": "https://github.com/download/Parashell_2.3.4-Windows-x86_64-installer-1.exe-SHA256.txt",
                "size": 128,
            },
            {
                "name": "Parashell-2.3.4-Linux.AppImage",
                "browser_download_url": "https://github.com/download/app.AppImage",
                "size": 222,
            },
        ],
    }
    document.update(overrides)
    return document


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1.2.3", (1, 2, 3)),
        ("v1.2.3", (1, 2, 3)),
        ("V10.20.30", (10, 20, 30)),
        ("1.2", (1, 2, 0)),
        ("  2.0.1  ", (2, 0, 1)),
        ("1.2.3-beta.1", (1, 2, 3)),
        ("1.2.3+build9", (1, 2, 3)),
    ],
)
def test_parse_version_accepts_common_forms(value, expected):
    parsed = core.parse_version(value)
    assert parsed.as_tuple() == expected


def test_parse_version_captures_prerelease_suffix():
    parsed = core.parse_version("1.2.3-beta.1")
    assert parsed.prerelease == "beta.1"
    assert parsed.normalized() == "1.2.3"


@pytest.mark.parametrize("value", ["", "abc", "v", "1.x.3", "..", "latest"])
def test_parse_version_rejects_garbage(value):
    with pytest.raises(core.DropsiteError) as exc:
        core.parse_version(value)
    assert exc.value.status_code == 422


def test_parse_version_rejects_non_string():
    with pytest.raises(core.DropsiteError):
        core.parse_version(123)  # type: ignore[arg-type]


def test_build_release_info_prefers_windows_installer_asset():
    info = core.build_release_info(release_document())
    assert info.version == "2.3.4"
    assert (info.major, info.minor, info.patch) == (2, 3, 4)
    assert info.tag == "v2.3.4"
    assert info.name == "Parashell 2.3.4"
    assert info.notes == "Release notes for 2.3.4"
    assert info.download_url == (
        "https://github.com/download/Parashell_2.3.4-Windows-x86_64-installer-1.exe"
    )
    assert info.checksum_url == (
        "https://github.com/download/Parashell_2.3.4-Windows-x86_64-installer-1.exe-SHA256.txt"
    )
    assert info.asset_name == "Parashell_2.3.4-Windows-x86_64-installer-1.exe"
    assert info.asset_size == 123456
    assert info.installer_build == 1
    assert info.prerelease is False


def test_build_release_info_exposes_all_binary_and_non_binary_assets():
    info = core.build_release_info(release_document())
    names = [asset.name for asset in info.assets]
    assert names == [
        "Parashell_2.3.4-Windows-x86_64-installer-1.exe",
        "Parashell_2.3.4-Windows-x86_64-installer-1.exe-SHA256.txt",
        "Parashell-2.3.4-Linux.AppImage",
    ]
    windows = info.assets[0]
    assert windows.download_url == (
        "https://github.com/download/Parashell_2.3.4-Windows-x86_64-installer-1.exe"
    )
    assert windows.size == 123456


def test_build_release_info_assets_skip_malformed_entries():
    assets = release_document()["assets"] + [
        {"name": "good.exe", "browser_download_url": "https://x/good.exe"},
        {"name": "", "browser_download_url": "https://x/blank.exe"},
        {"name": "nourl.dmg"},
        "not-a-dict",
    ]
    info = core.build_release_info(release_document(assets=assets))
    assert [asset.name for asset in info.assets][-1] == "good.exe"
    assert info.assets[-1].size is None
    assert info.assets[-1].content_type is None


def test_build_release_info_rejects_release_without_assets():
    with pytest.raises(core.DropsiteError, match="asset list"):
        core.build_release_info(release_document(assets=None))


def _real_release_assets(tag: str = "1.0.0") -> list[dict]:
    base = "https://github.com/download"
    names = [
        f"parashell_source_{tag}.tar.gz",
        f"parashell_source_{tag}.tar.gz-SHA256.txt",
        f"Parashell_{tag}-Windows-x86_64.7z",
        f"Parashell_{tag}-Windows-x86_64.7z-SHA256.txt",
        f"Parashell_{tag}-Windows-x86_64-installer.exe",
        f"Parashell_{tag}-Windows-x86_64-installer.exe-SHA256.txt",
        f"Parashell_{tag}-macOS11-arm64.dmg",
        f"Parashell_{tag}-macOS11-arm64.dmg-SHA256.txt",
        f"Parashell_{tag}-macOS15-arm64.dmg",
        f"Parashell_{tag}-macOS15-arm64.dmg-SHA256.txt",
        f"Parashell_{tag}-Linux-x86_64.AppImage",
        f"Parashell_{tag}-Linux-x86_64.AppImage.zsync",
        f"Parashell_{tag}-Linux-x86_64.AppImage-SHA256.txt",
    ]
    return [
        {
            "name": name,
            "browser_download_url": f"{base}/{name}",
            "size": 123456,
        }
        for name in names
    ]


def test_real_release_naming_selects_windows_installer_as_download_url():
    document = release_document(tag_name="1.0.0", assets=_real_release_assets())
    info = core.build_release_info(document)
    assert info.download_url.endswith("Parashell_1.0.0-Windows-x86_64-installer.exe")
    assert info.asset_name == "Parashell_1.0.0-Windows-x86_64-installer.exe"
    exposed = {asset.name for asset in info.assets}
    assert "Parashell_1.0.0-Windows-x86_64-installer.exe" in exposed
    assert "Parashell_1.0.0-macOS11-arm64.dmg" in exposed
    assert "Parashell_1.0.0-Linux-x86_64.AppImage" in exposed
    assert "parashell_source_1.0.0.tar.gz" in exposed


def test_build_release_info_rejects_non_installer_binary():
    document = release_document(
        assets=[
            {
                "name": "Parashell-2.3.4.msi",
                "browser_download_url": "https://github.com/download/plain.msi",
                "size": 5,
            }
        ]
    )
    with pytest.raises(core.DropsiteError, match="exact Windows"):
        core.build_release_info(document)


def test_build_release_info_rejects_missing_installer_assets():
    for assets in (
        [],
        [
            {
                "name": "checksums.txt",
                "browser_download_url": "https://github.com/download/checksums.txt",
                "size": 5,
            }
        ],
    ):
        with pytest.raises(core.DropsiteError, match="exact Windows"):
            core.build_release_info(release_document(assets=assets))


@pytest.mark.parametrize(
    "document",
    [
        {"assets": []},
        {"tag_name": "   ", "html_url": "https://x"},
        {"tag_name": 5, "html_url": "https://x"},
    ],
)
def test_build_release_info_rejects_missing_tag(document):
    with pytest.raises(core.DropsiteError):
        core.build_release_info(document)


def test_build_release_info_requires_exact_installer_without_asset():
    with pytest.raises(core.DropsiteError, match="exact Windows"):
        core.build_release_info({"tag_name": "v1.0.0", "assets": []})


@pytest.mark.parametrize(
    ("current", "latest_tag", "expected"),
    [
        ("2.3.3", "v2.3.4", True),
        ("2.3.4", "v2.3.4", False),
        ("2.4.0", "v2.3.4", False),
        ("1.9.9", "v2.0.0", True),
        ("2.3.4", "v2.4.0", True),
    ],
)
def test_is_update_available(current, latest_tag, expected):
    version = latest_tag.removeprefix("v")
    info = core.build_release_info(
        release_document(tag_name=latest_tag, assets=_real_release_assets(version))
    )
    assert core.is_update_available(core.parse_version(current), info) is expected


def test_fetch_latest_release_builds_authorized_request(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["method"] = request.get_method()
        captured["auth"] = request.headers.get("Authorization")
        captured["accept"] = request.headers["Accept"]
        captured["timeout"] = timeout
        return BytesResponse(release_document())

    monkeypatch.setattr(core, "urlopen", fake_urlopen)
    document = core.fetch_latest_release("owner/repo", "ghs_token")
    assert document["tag_name"] == "v2.3.4"
    assert captured["url"] == "https://api.github.com/repos/owner/repo/releases/latest"
    assert captured["method"] == "GET"
    assert captured["auth"] == "Bearer ghs_token"
    assert captured["accept"] == "application/vnd.github+json"
    assert captured["timeout"] == 15


def test_fetch_latest_release_omits_auth_without_token(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["auth"] = request.headers.get("Authorization")
        return BytesResponse(release_document())

    monkeypatch.setattr(core, "urlopen", fake_urlopen)
    core.fetch_latest_release("owner/repo", None)
    assert captured["auth"] is None


@pytest.mark.parametrize(
    ("code", "detail"),
    [
        (404, "no published release"),
        (401, "not authorized"),
        (403, "not authorized"),
        (500, "GitHub rejected"),
    ],
)
def test_fetch_latest_release_maps_http_errors(monkeypatch, code, detail):
    def fake_urlopen(*args, **kwargs):
        raise HTTPError("url", code, "err", {}, None)

    monkeypatch.setattr(core, "urlopen", fake_urlopen)
    with pytest.raises(core.DropsiteError) as exc:
        core.fetch_latest_release("owner/repo", None)
    assert exc.value.status_code == 502
    assert detail in exc.value.detail


@pytest.mark.parametrize("error", [URLError("down"), OSError("down"), ValueError("x")])
def test_fetch_latest_release_maps_transport_errors(monkeypatch, error):
    def fake_urlopen(*args, **kwargs):
        raise error

    monkeypatch.setattr(core, "urlopen", fake_urlopen)
    with pytest.raises(core.DropsiteError, match="failed to reach GitHub"):
        core.fetch_latest_release("owner/repo", None)


def test_fetch_latest_release_rejects_non_object(monkeypatch):
    monkeypatch.setattr(core, "urlopen", lambda *a, **k: BytesResponse([1, 2, 3]))
    with pytest.raises(core.DropsiteError, match="unexpected response"):
        core.fetch_latest_release("owner/repo", None)


def test_release_cache_caches_until_expiry():
    calls = []
    cache = core.ReleaseCache(60)

    def loader():
        calls.append(1)
        return core.build_release_info(release_document())

    first = cache.get(loader)
    second = cache.get(loader)
    assert first == second
    assert len(calls) == 1


def test_release_cache_reloads_after_clear():
    calls = []
    cache = core.ReleaseCache(60)

    def loader():
        calls.append(1)
        return core.build_release_info(release_document())

    cache.get(loader)
    cache.clear()
    cache.get(loader)
    assert len(calls) == 2


def test_release_cache_zero_ttl_always_reloads():
    calls = []
    cache = core.ReleaseCache(0)

    def loader():
        calls.append(1)
        return core.build_release_info(release_document())

    cache.get(loader)
    cache.get(loader)
    assert len(calls) == 2


@pytest.mark.parametrize("value", [None, "", "   "])
def test_require_env_rejects_missing_values(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("MISSING_ENV", raising=False)
    else:
        monkeypatch.setenv("MISSING_ENV", value)
    with pytest.raises(RuntimeError, match="missing required environment variable"):
        main._require_env("MISSING_ENV")


def test_settings_loads_repo_token_and_ttl(monkeypatch):
    monkeypatch.setenv("GITHUB_REPO", " owner/repo/ ")
    monkeypatch.setenv("GITHUB_TOKEN", " token ")
    monkeypatch.setenv("DROPSITE_CACHE_TTL_SECONDS", "120")
    settings = main.Settings()
    assert settings.github_repo == "owner/repo"
    assert settings.github_token == "token"
    assert settings.cache_ttl_seconds == 120.0


def test_settings_defaults_ttl_and_optional_token(monkeypatch):
    monkeypatch.setenv("GITHUB_REPO", "owner/repo")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("DROPSITE_CACHE_TTL_SECONDS", raising=False)
    settings = main.Settings()
    assert settings.github_token is None
    assert settings.cache_ttl_seconds == 300.0


@pytest.mark.parametrize("repo", ["repo-only", "/name", "owner/", "  "])
def test_settings_rejects_bad_repo(monkeypatch, repo):
    monkeypatch.setenv("GITHUB_REPO", repo)
    with pytest.raises(RuntimeError):
        main.Settings()


@pytest.mark.parametrize("value", ["-1", "abc"])
def test_settings_rejects_bad_ttl(monkeypatch, value):
    monkeypatch.setenv("GITHUB_REPO", "owner/repo")
    monkeypatch.setenv("DROPSITE_CACHE_TTL_SECONDS", value)
    with pytest.raises(RuntimeError):
        main.Settings()


@pytest.mark.parametrize(
    ("headers", "client_host", "expected"),
    [
        ({"x-forwarded-for": "203.0.113.5, 10.0.0.1"}, "10.0.0.1", "203.0.113.5"),
        ({}, "198.51.100.7", "198.51.100.7"),
        ({"x-forwarded-for": "   "}, "198.51.100.7", "198.51.100.7"),
        ({}, None, "unknown"),
    ],
)
def test_client_ip(headers, client_host, expected):
    client = SimpleNamespace(host=client_host) if client_host else None
    request = SimpleNamespace(headers=headers, client=client)
    assert main._client_ip(request) == expected


def _install_endpoint_state(monkeypatch, *, document=None, ttl=60):
    main.app.state.settings = SimpleNamespace(
        github_repo="owner/repo", github_token=None, cache_ttl_seconds=ttl
    )
    main.app.state.release_cache = core.ReleaseCache(ttl)
    main.app.state.rate_limiter = None
    monkeypatch.setattr(
        main, "fetch_latest_release", lambda repo, token: document or release_document()
    )


def test_healthz_endpoint():
    client = TestClient(main.app)
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_latest_endpoint_returns_release(monkeypatch):
    _install_endpoint_state(monkeypatch)
    response = TestClient(main.app).get("/latest")
    assert response.status_code == 200
    body = response.json()
    assert body["version"] == "2.3.4"
    assert body["download_url"] == (
        "https://github.com/download/Parashell_2.3.4-Windows-x86_64-installer-1.exe"
    )
    assert body["major"] == 2 and body["minor"] == 3 and body["patch"] == 4


def test_latest_endpoint_maps_github_errors(monkeypatch):
    main.app.state.settings = SimpleNamespace(
        github_repo="owner/repo", github_token=None, cache_ttl_seconds=0
    )
    main.app.state.release_cache = core.ReleaseCache(0)
    main.app.state.rate_limiter = None

    def boom(repo, token):
        raise core.DropsiteError(502, "failed to reach GitHub")

    monkeypatch.setattr(main, "fetch_latest_release", boom)
    response = TestClient(main.app).get("/latest")
    assert response.status_code == 502
    assert response.json()["detail"] == "failed to reach GitHub"


def test_check_endpoint_reports_update_available(monkeypatch):
    _install_endpoint_state(monkeypatch)
    response = TestClient(main.app).get("/check", params={"current": "2.3.3"})
    assert response.status_code == 200
    body = response.json()
    assert body["update_available"] is True
    assert body["current_version"] == "2.3.3"
    assert body["latest"]["version"] == "2.3.4"


def test_check_endpoint_reports_up_to_date(monkeypatch):
    _install_endpoint_state(monkeypatch)
    response = TestClient(main.app).get("/check", params={"current": "v2.3.4"})
    assert response.status_code == 200
    assert response.json()["update_available"] is False


def test_check_endpoint_rejects_bad_current(monkeypatch):
    _install_endpoint_state(monkeypatch)
    response = TestClient(main.app).get("/check", params={"current": "nonsense"})
    assert response.status_code == 422


def test_check_endpoint_requires_current(monkeypatch):
    _install_endpoint_state(monkeypatch)
    response = TestClient(main.app).get("/check")
    assert response.status_code == 422


def test_endpoints_enforce_rate_limit(monkeypatch):
    from fastapi import HTTPException

    _install_endpoint_state(monkeypatch)

    class Blocker:
        def check(self, client_ip):
            raise HTTPException(status_code=429, detail="rate limit exceeded")

    main.app.state.rate_limiter = Blocker()
    response = TestClient(main.app).get("/latest")
    assert response.status_code == 429
    main.app.state.rate_limiter = None


def _macos_release_document() -> dict:
    return release_document(
        assets=[
            {
                "name": "Parashell_2.3.4-Windows-x86_64-installer-1.exe",
                "browser_download_url": "https://github.com/download/Parashell_2.3.4-Windows-x86_64-installer-1.exe",
                "size": 123456,
            },
            {
                "name": "Parashell_2.3.4-Windows-x86_64-installer-1.exe-SHA256.txt",
                "browser_download_url": "https://github.com/download/Parashell_2.3.4-Windows-x86_64-installer-1.exe-SHA256.txt",
                "size": 128,
            },
            {
                "name": "Parashell_2.3.4-macOS11-arm64.dmg",
                "browser_download_url": "https://github.com/download/Parashell_2.3.4-macOS11-arm64.dmg",
                "size": 900001,
            },
            {
                "name": "Parashell_2.3.4-macOS11-arm64.dmg.sparkle.json",
                "browser_download_url": "https://github.com/download/Parashell_2.3.4-macOS11-arm64.dmg.sparkle.json",
                "size": 90,
            },
            {
                "name": "Parashell_2.3.4-macOS15-arm64.dmg",
                "browser_download_url": "https://github.com/download/Parashell_2.3.4-macOS15-arm64.dmg",
                "size": 900002,
            },
            {
                "name": "Parashell_2.3.4-macOS15-arm64.dmg.sparkle.json",
                "browser_download_url": "https://github.com/download/Parashell_2.3.4-macOS15-arm64.dmg.sparkle.json",
                "size": 92,
            },
        ]
    )


_SIDECAR_PAYLOADS = {
    "https://github.com/download/Parashell_2.3.4-macOS11-arm64.dmg.sparkle.json": {
        "edSignature": "AAAAsig11==",
        "length": 900001,
    },
    "https://github.com/download/Parashell_2.3.4-macOS15-arm64.dmg.sparkle.json": {
        "edSignature": "BBBBsig15==",
        "length": 900002,
    },
}


def _install_sidecar_fetch(monkeypatch):
    def fake_fetch(url):
        payload = _SIDECAR_PAYLOADS.get(url)
        if payload is None:
            raise core.DropsiteError(502, "failed to fetch a release asset")
        return json.dumps(payload).encode("utf-8")

    monkeypatch.setattr(core, "_fetch_url_bytes", fake_fetch)


def test_select_macos_updates_builds_entries(monkeypatch):
    _install_sidecar_fetch(monkeypatch)
    release = core.build_release_info(_macos_release_document())
    entries = core.select_macos_updates(release)
    assert [entry.minimum_system_version for entry in entries] == ["11.0", "15.0"]
    assert entries[0].url.endswith("macOS11-arm64.dmg")
    assert entries[0].ed_signature == "AAAAsig11=="
    assert entries[0].length == 900001
    assert entries[1].ed_signature == "BBBBsig15=="


def test_select_macos_updates_skips_dmg_without_sidecar(monkeypatch):
    _install_sidecar_fetch(monkeypatch)
    document = _macos_release_document()
    document["assets"] = [
        asset
        for asset in document["assets"]
        if asset["name"] != "Parashell_2.3.4-macOS15-arm64.dmg.sparkle.json"
    ]
    release = core.build_release_info(document)
    entries = core.select_macos_updates(release)
    assert [entry.minimum_system_version for entry in entries] == ["11.0"]


def test_select_macos_updates_requires_signature(monkeypatch):
    def bad_fetch(url):
        return json.dumps({"length": 900001}).encode("utf-8")

    monkeypatch.setattr(core, "_fetch_url_bytes", bad_fetch)
    release = core.build_release_info(_macos_release_document())
    with pytest.raises(core.DropsiteError) as exc:
        core.select_macos_updates(release)
    assert exc.value.status_code == 502


def test_build_appcast_emits_enclosures(monkeypatch):
    _install_sidecar_fetch(monkeypatch)
    release = core.build_release_info(_macos_release_document())
    entries = core.select_macos_updates(release)
    xml = core.build_appcast(release, entries)
    assert xml.startswith("<?xml")
    assert 'sparkle:edSignature="AAAAsig11=="' in xml
    assert "<sparkle:minimumSystemVersion>11.0</sparkle:minimumSystemVersion>" in xml
    root = ElementTree.fromstring(xml)
    items = root.findall("./channel/item")
    assert len(items) == 2
    enclosure = items[0].find("enclosure")
    assert enclosure is not None
    assert enclosure.attrib["length"] == "900001"
    assert enclosure.attrib["url"].endswith("macOS11-arm64.dmg")


def test_appcast_endpoint_returns_feed(monkeypatch):
    _install_endpoint_state(monkeypatch, document=_macos_release_document())
    _install_sidecar_fetch(monkeypatch)
    response = TestClient(main.app).get("/appcast.xml")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/rss+xml")
    root = ElementTree.fromstring(response.text)
    assert len(root.findall("./channel/item")) == 2


def test_appcast_endpoint_502_without_signed_dmg(monkeypatch):
    _install_endpoint_state(monkeypatch)
    response = TestClient(main.app).get("/appcast.xml")
    assert response.status_code == 502
    assert response.json()["detail"] == "release has no signed macOS disk image"
