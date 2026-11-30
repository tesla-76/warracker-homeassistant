"""Tests for the Warracker API helpers."""

from __future__ import annotations

import pytest

from custom_components.warracker.api import base_url_host, normalize_base_url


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
