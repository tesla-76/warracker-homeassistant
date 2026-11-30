"""The Warracker integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import WarrackerCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.CALENDAR,
    Platform.BUTTON,
]

WarrackerConfigEntry = ConfigEntry[WarrackerCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: WarrackerConfigEntry) -> bool:
    """Set up Warracker from a config entry."""
    # First refresh raises ConfigEntryNotReady on transport errors (auto-retry)
    # and ConfigEntryAuthFailed on rejected credentials (triggers reauth).
    coordinator = WarrackerCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator

    async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
        # Options change the currency, the calendar filter and the interval:
        # a reload applies all three without a restart.
        await hass.config_entries.async_reload(entry.entry_id)

    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: WarrackerConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.api.async_close()
    return unload_ok


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate config entries (schema v1 from day one)."""
    if entry.version > 1:
        _LOGGER.error("Warracker entry version %s newer than supported", entry.version)
        return False
    return True
