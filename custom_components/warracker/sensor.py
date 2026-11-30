"""Sensor platform for Warracker."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import WarrackerConfigEntry
from .coordinator import WarrackerCoordinator, WarrackerData
from .entity import WarrackerEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class WarrackerSensorDescription(SensorEntityDescription):
    value_fn: Callable[[WarrackerData], Any]
    attrs_fn: Callable[[WarrackerData], dict[str, Any]] | None = None


DESCRIPTIONS: tuple[WarrackerSensorDescription, ...] = (
    WarrackerSensorDescription(
        key="total",
        translation_key="total",
        icon="mdi:clipboard-list-outline",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data["total"],
    ),
    WarrackerSensorDescription(
        key="active",
        translation_key="active",
        icon="mdi:shield-check-outline",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data["active"],
    ),
    WarrackerSensorDescription(
        key="expiring_soon",
        translation_key="expiring_soon",
        icon="mdi:clock-alert-outline",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data["expiring_soon"],
        attrs_fn=lambda data: {"window_days": data["expiring_soon_days"]},
    ),
    WarrackerSensorDescription(
        key="expired",
        translation_key="expired",
        icon="mdi:shield-off-outline",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data["expired"],
    ),
    WarrackerSensorDescription(
        key="archived",
        translation_key="archived",
        icon="mdi:archive-outline",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data["archived"],
    ),
    WarrackerSensorDescription(
        key="voided",
        translation_key="voided",
        icon="mdi:cancel",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data["voided"],
    ),
    WarrackerSensorDescription(
        key="total_value",
        translation_key="total_value",
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
        suggested_display_precision=2,
        value_fn=lambda data: data["total_value"],
        attrs_fn=lambda data: {"currency_code": data["currency_code"]},
    ),
    WarrackerSensorDescription(
        key="next_expiration",
        translation_key="next_expiration",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda data: data["next_expiration_date"],
        attrs_fn=lambda data: {
            "warranties": [
                {
                    "id": warranty.get("id"),
                    "name": warranty.get("product_name"),
                    "expiration_date": warranty["expiration_date"].isoformat(),
                    "vendor": warranty.get("vendor"),
                }
                for warranty in data["next_expirations"]
                if warranty.get("expiration_date")
            ]
        },
    ),
    WarrackerSensorDescription(
        key="days_to_next_expiration",
        translation_key="days_to_next_expiration",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.DAYS,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:calendar-clock",
        value_fn=lambda data: data["days_to_next_expiration"],
    ),
    WarrackerSensorDescription(
        key="expiring_90_days",
        translation_key="expiring_90_days",
        icon="mdi:calendar-month-outline",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data["expiring_within_90_days"],
    ),
    WarrackerSensorDescription(
        key="server_version",
        translation_key="server_version",
        icon="mdi:information-outline",
        value_fn=lambda data: data["server_version"],
    ),
)


class WarrackerSensor(WarrackerEntity, SensorEntity):
    """One statistic exposed by Warracker."""

    entity_description: WarrackerSensorDescription

    def __init__(
        self,
        coordinator: WarrackerCoordinator,
        description: WarrackerSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{description.key}"

    @property
    def native_value(self) -> Any:
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def native_unit_of_measurement(self) -> str | None:
        if self.entity_description.key == "total_value":
            data = self.coordinator.data or {}
            return data.get("currency_code")
        return self.entity_description.native_unit_of_measurement

    @property
    def device_class(self) -> SensorDeviceClass | None:
        # A monetary sensor without a known ISO code would fail validation.
        if (
            self.entity_description.key == "total_value"
            and not self.native_unit_of_measurement
        ):
            return None
        return self.entity_description.device_class

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.coordinator.data is None or self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.coordinator.data)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WarrackerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        WarrackerSensor(coordinator, description) for description in DESCRIPTIONS
    )
