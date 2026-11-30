"""Tests for the Warracker API helpers."""

from __future__ import annotations

import pytest

from custom_components.warracker.api import (
    base_url_host,
    normalize_base_url,
    parse_server_version,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("http://192.168.1.32", "http://192.168.1.32"),
        ("http://192.168.1.32/", "http://192.168.1.32"),
        ("192.168.1.32", "http://192.168.1.32"),
        ("192.168.1.32:8080", "http://192.168.1.32:8080"),
        ("https://warranty.example.com/", "https://warranty.example.com"),
        ("https://warranty.example.com/api/", "https://warranty.example.com"),
        ("  http://192.168.1.32/api  ", "http://192.168.1.32"),
        ("", ""),
    ],
)
def test_normalize_base_url(raw: str, expected: str) -> None:
    assert normalize_base_url(raw) == expected


def test_base_url_host() -> None:
    assert base_url_host("http://192.168.1.32:8080/api") == "192.168.1.32:8080"
    assert base_url_host("https://warranty.example.com") == "warranty.example.com"


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        (
            '<div class="version" id="versionDisplay" data-i18n="about.version">'
            "Version v1.0.8</div>",
            "1.0.8",
        ),
        ('<div id="versionDisplay">Versione v1.2</div>', "1.2"),
        ('<div id="versionDisplay">Version 2.0.1</div>', "2.0.1"),
        ("<p>Version v0.9.12</p>", "0.9.12"),
        ('<script src="app.js?v=20261129001"></script>', None),
        ("<html><body>nothing here</body></html>", None),
        ("", None),
    ],
)
def test_parse_server_version(html: str, expected: str | None) -> None:
    assert parse_server_version(html) == expected
