"""Tests for the Warracker coordinator."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock

import pytest
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.warracker.const import CONF_CURRENCY_CODE, DOMAIN
from custom_components.warracker.coordinator import WarrackerCoordinator
from custom_components.warracker.exceptions import (
    WarrackerAuthError,
    WarrackerConnectionError,
    WarrackerRateLimitError,
    WarrackerSignInDisabledError,
)

from .conftest import MOCK_CONFIG, build_statistics


def _entry(**options) -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, options=options)


async def test_update_maps_statistics(hass, mock_api) -> None:
    entry = _entry()
    entry.add_to_hass(hass)
    coordinator = WarrackerCoordinator(hass, entry)

    data = await coordinator._async_update_data()

    today = dt_util.now().date()
    assert data["total"] == 5
    assert data["active"] == 3
    assert data["expiring_soon"] == 1
    assert data["expiring_soon_days"] == 30
    assert data["total_value"] == 1250.5
    assert data["currency_code"] == "EUR"
    assert data["expiring_within_90_days"] == 2
    assert data["next_expiration_date"] == today + timedelta(days=10)
    assert data["days_to_next_expiration"] == 10
    assert [warranty["id"] for warranty in data["next_expirations"]] == [1, 2]
    assert data["warranties"][0]["tags"] == ["tech"]
    assert data["warranties"][0]["purchase_date"] is not None


async def test_expired_token_triggers_one_login(hass, mock_api) -> None:
    entry = _entry()
    entry.add_to_hass(hass)
    coordinator = WarrackerCoordinator(hass, entry)
    mock_api.token = "expired"
    mock_api.async_get_statistics = AsyncMock(
        side_effect=[WarrackerAuthError("expired"), build_statistics()]
    )

    data = await coordinator._async_update_data()

    assert data["active"] == 3
    mock_api.async_login.assert_awaited_once()


async def test_rejected_credentials_raise_auth_failed(hass, mock_api) -> None:
    entry = _entry()
    entry.add_to_hass(hass)
    coordinator = WarrackerCoordinator(hass, entry)
    mock_api.token = "expired"
    mock_api.async_get_statistics = AsyncMock(
        side_effect=WarrackerAuthError("invalid token")
    )
    mock_api.async_login = AsyncMock(
        side_effect=WarrackerAuthError("invalid username or password")
    )

    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()


async def test_oidc_only_raises_auth_failed(hass, mock_api) -> None:
    entry = _entry()
    entry.add_to_hass(hass)
    coordinator = WarrackerCoordinator(hass, entry)
    mock_api.token = None
    mock_api.async_login = AsyncMock(
        side_effect=WarrackerSignInDisabledError("Local sign-in is disabled")
    )

    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()


async def test_rate_limit_raises_update_failed(hass, mock_api) -> None:
    entry = _entry()
    entry.add_to_hass(hass)
    coordinator = WarrackerCoordinator(hass, entry)
    mock_api.token = None
    mock_api.async_login = AsyncMock(
        side_effect=WarrackerRateLimitError("too many", retry_after=300)
    )

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()


async def test_connection_error_raises_update_failed(hass, mock_api) -> None:
    entry = _entry()
    entry.add_to_hass(hass)
    coordinator = WarrackerCoordinator(hass, entry)
    mock_api.async_get_statistics = AsyncMock(
        side_effect=WarrackerConnectionError("timeout")
    )

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()


async def test_currency_override_in_options(hass, mock_api) -> None:
    entry = _entry(**{CONF_CURRENCY_CODE: "usd"})
    entry.add_to_hass(hass)
    coordinator = WarrackerCoordinator(hass, entry)

    data = await coordinator._async_update_data()

    assert data["currency_code"] == "USD"


async def test_preferences_fetched_once(hass, mock_api) -> None:
    entry = _entry()
    entry.add_to_hass(hass)
    coordinator = WarrackerCoordinator(hass, entry)

    await coordinator._async_update_data()
    await coordinator._async_update_data()

    mock_api.async_get_preferences.assert_awaited_once()
