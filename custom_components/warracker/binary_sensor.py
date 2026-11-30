"""Binary sensor platform for Warracker."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import WarrackerConfigEntry
from .coordinator import WarrackerCoordinator
from .entity import WarrackerEntity

PARALLEL_UPDATES = 0


class WarrackerExpiringSoonSensor(WarrackerEntity, BinarySensorEntity):
    """On while at least one warranty is inside the expiring-soon window."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_translation_key = "expiring_soon_alert"

    def __init__(self, coordinator: WarrackerCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_expiring_soon_alert"
        )

    @property
    def is_on(self) -> bool | None:
        if not self.coordinator.last_update_success:
            return None
        if self.coordinator.data is None:
            return None
        return self.coordinator.data["expiring_soon"] > 0

    @property
    def extra_state_attributes(self) -> dict[str, int] | None:
        if self.coordinator.data is None:
            return None
        return {
            "expiring_soon": self.coordinator.data["expiring_soon"],
            "window_days": self.coordinator.data["expiring_soon_days"],
        }


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WarrackerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities([WarrackerExpiringSoonSensor(coordinator)])
