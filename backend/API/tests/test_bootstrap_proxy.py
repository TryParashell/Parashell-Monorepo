from __future__ import annotations

import importlib
import asyncio

import pytest


@pytest.mark.parametrize("header", ["Connection", "Keep-Alive", "Proxy-Authenticate", "Proxy-Authorization", "TE", "Trailers", "Transfer-Encoding", "Upgrade", "Host"])
def test_filtered_headers_drops_hop_by_hop(proxy, header):
    assert proxy._filtered_headers([(header, "x"), ("x-custom", "y")]) == {"x-custom": "y"}


@pytest.mark.parametrize("header", ["authorization", "content-type", "x-custom", "accept", "user-agent"])
def test_filtered_headers_keeps_end_to_end(proxy, header):
    assert proxy._filtered_headers([(header, "value")]) == {header: "value"}


def test_liveliness(proxy):
    assert asyncio.run(proxy.liveliness()) == {"status": "ok"}


def test_readiness_ready(proxy, monkeypatch):
    monkeypatch.setattr(proxy, "_wait_for_upstream", lambda: __import__("asyncio").sleep(0, True))
    response = asyncio.run(proxy.readiness())
    assert response.status_code == 200


def test_readiness_start_error(proxy, monkeypatch):
    proxy._litellm_start_error = "boom"
    monkeypatch.setattr(proxy, "_wait_for_upstream", lambda: __import__("asyncio").sleep(0, False))
    response = asyncio.run(proxy.readiness())
    assert response.status_code == 502


def test_readiness_starting(proxy, monkeypatch):
    monkeypatch.setattr(proxy, "_wait_for_upstream", lambda: __import__("asyncio").sleep(0, False))
    response = asyncio.run(proxy.readiness())
    assert response.status_code == 503
    assert response.headers["retry-after"] == "2"
