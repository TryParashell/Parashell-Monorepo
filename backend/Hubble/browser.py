from __future__ import annotations

import logging
import os
import threading
from contextlib import contextmanager

from camoufox.sync_api import Camoufox
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from core import HubbleError

logger = logging.getLogger("hubble.browser")

_BROWSER_LOCK = threading.Lock()
_NAV_TIMEOUT_MS = 60_000
_CONTENT_TIMEOUT_MS = 30_000
_SETTLE_MS = 1_200
_CHALLENGE_ATTEMPTS = 3


def _headless_mode() -> object:
    value = os.environ.get("HUBBLE_CAMOUFOX_HEADLESS", "").strip().lower()
    if value == "virtual":
        return "virtual"
    if value in ("false", "0", "no", "off"):
        return False
    return True


def _spoof_os() -> object:
    value = os.environ.get("HUBBLE_CAMOUFOX_OS", "").strip().lower()
    if value in ("windows", "macos", "linux"):
        return value
    return ["windows", "macos", "linux"]


def launch_options() -> dict:
    return {
        "headless": _headless_mode(),
        "humanize": True,
        "os": _spoof_os(),
        "block_images": False,
    }


def _require_browser_installed(target: str) -> None:
    try:
        from camoufox.pkgman import camoufox_path

        camoufox_path(download_if_missing=False)
    except Exception as exc:
        logger.exception("camoufox browser binary unavailable for %s", target)
        raise HubbleError(503, f"{target} is temporarily unavailable") from exc


@contextmanager
def session(target: str):
    _require_browser_installed(target)
    with _BROWSER_LOCK:
        try:
            with Camoufox(**launch_options()) as browser:
                yield browser.new_page()
        except HubbleError:
            raise
        except Exception as exc:
            logger.exception("browser session failed for %s", target)
            raise HubbleError(502, f"couldn't reach {target}") from exc


def navigate(page, url: str, content_selector: str) -> str:
    for attempt in range(_CHALLENGE_ATTEMPTS):
        page.goto(url, wait_until="domcontentloaded", timeout=_NAV_TIMEOUT_MS)
        try:
            page.wait_for_selector(content_selector, timeout=_CONTENT_TIMEOUT_MS)
            page.wait_for_timeout(_SETTLE_MS)
            return page.content()
        except PlaywrightTimeoutError:
            logger.warning(
                "selector %s timed out on %s (attempt %d/%d)",
                content_selector,
                url,
                attempt + 1,
                _CHALLENGE_ATTEMPTS,
            )
            page.wait_for_timeout(2_000)
            content = page.content()
            marker = content_selector.lstrip("#.")
            if marker in content:
                return content
            if attempt == _CHALLENGE_ATTEMPTS - 1:
                return content
    return page.content()
