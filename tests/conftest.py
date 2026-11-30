"""Fixtures for Warracker tests."""

from __future__ import annotations

import sys
from collections.abc import Generator
from datetime import date, timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
import pytest_socket
from homeassistant.util import dt as dt_util

from custom_components.warracker.const import (
    CONF_PASSWORD,
    CONF_URL,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
)

# The Home Assistant test harness imports its event loop policy, which on
# Windows needs a socket pair; pytest-socket's global block would break every
# fixture. Tests here never touch the network (the API is mocked), so the
# block is neutralized on Windows only.
if sys.platform == "win32":  # pragma: no cover - platform specific
    pytest_socket.disable_socket = lambda *args, **kwargs: None  # noqa: ARG005


MOCK_CONFIG = {
    CONF_URL: "http://192.168.1.32",
    CONF_USERNAME: "tester",
    CONF_PASSWORD: "secret",
    CONF_VERIFY_SSL: True,
}

MOCK_USER = {
    "id": 1,
    "username": "tester",
    "email": "tester@example.com",
    "is_admin": False,
}

MOCK_PREFERENCES = {
    "expiring_soon_days": 30,
    "currency_symbol": "€",
    "timezone": "Europe/Rome",
}


def build_warranties(today: date) -> list[dict[str, Any]]:
    return [
        {
            "id": 1,
            "user_id": 1,
            "product_name": "Laptop",
            "purchase_date": (today - timedelta(days=355)).isoformat(),
            "expiration_date": (today + timedelta(days=10)).isoformat(),
            "purchase_price": 999.0,
            "currency": "EUR",
            "vendor": "Store A",
            "warranty_type": "manufacturer",
            "model_number": "X1",
            "product_url": "https://example.com/laptop",
            "notes": None,
            "is_lifetime": False,
            "is_archived": False,
            "is_voided": False,
            "tags": [{"id": 1, "name": "tech", "color": "#fff"}],
            "serial_numbers": ["SN1"],
        },
        {
            "id": 2,
            "user_id": 1,
            "product_name": "Phone",
            "purchase_date": (today - timedelta(days=100)).isoformat(),
            "expiration_date": (today + timedelta(days=40)).isoformat(),
            "purchase_price": 251.5,
            "currency": "EUR",
            "vendor": "Store B",
            "warranty_type": "retailer",
            "model_number": None,
            "product_url": None,
            "notes": None,
            "is_lifetime": False,
            "is_archived": False,
            "is_voided": False,
            "tags": [],
            "serial_numbers": [],
        },
        {
            "id": 3,
            "user_id": 1,
            "product_name": "Router",
            "purchase_date": (today - timedelta(days=400)).isoformat(),
            "expiration_date": (today - timedelta(days=5)).isoformat(),
            "purchase_price": None,
            "currency": None,
            "vendor": None,
            "warranty_type": None,
            "model_number": None,
            "product_url": None,
            "notes": None,
            "is_lifetime": False,
            "is_archived": False,
            "is_voided": False,
            "tags": [],
            "serial_numbers": [],
        },
        {
            "id": 4,
            "user_id": 1,
            "product_name": "Old TV",
            "purchase_date": (today - timedelta(days=900)).isoformat(),
            "expiration_date": (today + timedelta(days=20)).isoformat(),
            "purchase_price": 300.0,
            "currency": "EUR",
            "vendor": None,
            "warranty_type": None,
            "model_number": None,
            "product_url": None,
            "notes": None,
            "is_lifetime": False,
            "is_archived": True,
            "is_voided": False,
            "tags": [],
            "serial_numbers": [],
        },
        {
            "id": 5,
            "user_id": 1,
            "product_name": "Returned kettle",
            "purchase_date": (today - timedelta(days=30)).isoformat(),
            "expiration_date": (today + timedelta(days=2)).isoformat(),
            "purchase_price": 40.0,
            "currency": "EUR",
            "vendor": None,
            "warranty_type": None,
            "model_number": None,
            "product_url": None,
            "notes": None,
            "is_lifetime": False,
            "is_archived": False,
            "is_voided": True,
            "tags": [],
            "serial_numbers": [],
        },
        {
            "id": 6,
            "user_id": 1,
            "product_name": "Lifetime tool",
            "purchase_date": (today - timedelta(days=10)).isoformat(),
            "expiration_date": None,
            "purchase_price": None,
            "currency": None,
            "vendor": None,
            "warranty_type": None,
            "model_number": None,
            "product_url": None,
            "notes": None,
            "is_lifetime": True,
            "is_archived": False,
            "is_voided": False,
            "tags": [],
            "serial_numbers": [],
        },
    ]


def build_statistics(today: date | None = None) -> dict[str, Any]:
    today = today or dt_util.now().date()
    return {
        "total": 5,
        "active": 3,
        "expired": 1,
        "expiring_soon": 1,
        "archived": 1,
        "voided": 1,
        "total_value": 1250.5,
        "timeline": [{"year": today.year, "month": today.month, "count": 2}],
        "recent_warranties": [],
        "all_warranties": build_warranties(today),
    }


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
def mock_setup_entry() -> Generator[AsyncMock]:
    with patch(
        "custom_components.warracker.async_setup_entry",
        return_value=True,
    ) as mock:
        yield mock


@pytest.fixture
def mock_api() -> Generator[AsyncMock]:
    """Patch the API class used by the coordinator and return the instance."""
    with patch(
        "custom_components.warracker.coordinator.WarrackerApi",
        autospec=True,
    ) as api_cls:
        instance = api_cls.return_value
        instance.token = "token"
        instance.async_login = AsyncMock(return_value=MOCK_USER)
        instance.async_get_preferences = AsyncMock(return_value=MOCK_PREFERENCES)
        instance.async_get_statistics = AsyncMock(return_value=build_statistics())
        instance.async_get_server_version = AsyncMock(return_value="1.0.8")
        instance.async_close = AsyncMock(return_value=None)
        yield instance
