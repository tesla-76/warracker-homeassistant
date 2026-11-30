"""Button platform for Warracker."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import WarrackerConfigEntry
from .coordinator import WarrackerCoordinator
from .entity import WarrackerEntity

PARALLEL_UPDATES = 0


class WarrackerRefreshButton(WarrackerEntity, ButtonEntity):
    """Force a poll now, for example right after editing a warranty."""

    _attr_translation_key = "refresh"

    def __init__(self, coordinator: WarrackerCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_refresh"

    async def async_press(self) -> None:
        await self.coordinator.async_request_refresh()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WarrackerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities([WarrackerRefreshButton(coordinator)])
