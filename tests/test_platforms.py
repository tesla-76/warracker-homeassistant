"""Platform tests: sensors, binary sensor, calendar, button, diagnostics."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from homeassistant.components.calendar import DOMAIN as CALENDAR_DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.warracker.const import CONF_PASSWORD, DOMAIN
from custom_components.warracker.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import MOCK_CONFIG


async def _setup_entry(hass: HomeAssistant) -> tuple[MockConfigEntry, dict[str, str]]:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        unique_id="warracker_192_168_1_32_1",
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    entities = {
        entity.unique_id: entity.entity_id
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
    }
    return entry, entities


async def test_sensor_states(hass: HomeAssistant, mock_api) -> None:
    entry, entities = await _setup_entry(hass)
    today = dt_util.now().date()

    total = hass.states.get(entities[f"{entry.entry_id}_total"])
    assert total.state == "5"

    active = hass.states.get(entities[f"{entry.entry_id}_active"])
    assert active.state == "3"

    expiring = hass.states.get(entities[f"{entry.entry_id}_expiring_soon"])
    assert expiring.state == "1"
    assert expiring.attributes["window_days"] == 30

    ninety = hass.states.get(entities[f"{entry.entry_id}_expiring_90_days"])
    assert ninety.state == "2"

    value = hass.states.get(entities[f"{entry.entry_id}_total_value"])
    assert value.state == "1250.5"
    assert value.attributes["unit_of_measurement"] == "EUR"
    assert value.attributes["device_class"] == "monetary"
    assert value.attributes["currency_code"] == "EUR"

    next_expiration = hass.states.get(entities[f"{entry.entry_id}_next_expiration"])
    assert next_expiration.state == (today + timedelta(days=10)).isoformat()
    assert next_expiration.attributes["warranties"][0]["name"] == "Laptop"

    days = hass.states.get(entities[f"{entry.entry_id}_days_to_next_expiration"])
    assert days.state == "10"
    assert days.attributes["unit_of_measurement"] == "d"

    version = hass.states.get(entities[f"{entry.entry_id}_server_version"])
    assert version.state == "1.0.8"
    assert version.attributes["icon"] == "mdi:information-outline"


async def test_binary_sensor(hass: HomeAssistant, mock_api) -> None:
    entry, entities = await _setup_entry(hass)

    alert = hass.states.get(entities[f"{entry.entry_id}_expiring_soon_alert"])
    assert alert.state == "on"
    assert alert.attributes["window_days"] == 30
    assert alert.attributes["device_class"] == "problem"


async def test_calendar_events(hass: HomeAssistant, mock_api) -> None:
    entry, entities = await _setup_entry(hass)
    calendar_id = entities[f"{entry.entry_id}_warranties"]

    today = dt_util.now().date()
    start = datetime.combine(today, time.min)
    end = start + timedelta(days=60)

    response = await hass.services.async_call(
        CALENDAR_DOMAIN,
        "get_events",
        {
            "entity_id": calendar_id,
            "start_date_time": start.isoformat(),
            "end_date_time": end.isoformat(),
        },
        blocking=True,
        return_response=True,
    )

    events = response[calendar_id]["events"]
    assert [event["summary"] for event in events] == ["Laptop", "Phone"]
    assert events[0]["start"] == (today + timedelta(days=10)).isoformat()


async def test_refresh_button(hass: HomeAssistant, mock_api) -> None:
    entry, entities = await _setup_entry(hass)
    mock_api.async_get_statistics.reset_mock()

    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": entities[f"{entry.entry_id}_refresh"]},
        blocking=True,
    )
    await hass.async_block_till_done()

    assert mock_api.async_get_statistics.await_count == 1


async def test_device_reports_server_version(hass: HomeAssistant, mock_api) -> None:
    entry, _ = await _setup_entry(hass)

    registry = dr.async_get(hass)
    device = registry.async_get_device(identifiers={(DOMAIN, entry.entry_id)})
    assert device is not None
    assert device.sw_version == "1.0.8"
    assert device.configuration_url == MOCK_CONFIG["url"]
    # A service device, so HA labels sw_version as "Version", not "Firmware".
    assert device.entry_type == "service"
    assert device.hw_version is None

    # The about page is read once, not on every poll.
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert mock_api.async_get_server_version.await_count == 1


async def test_diagnostics_redacts_credentials(hass: HomeAssistant, mock_api) -> None:
    entry, _ = await _setup_entry(hass)

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert diagnostics["entry"]["data"][CONF_PASSWORD] == "**REDACTED**"
    assert diagnostics["coordinator"]["statistics"]["total"] == 5
    assert diagnostics["coordinator"]["warranties_tracked"] == 6
