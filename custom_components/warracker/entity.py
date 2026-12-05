"""Base entity for Warracker (one account, one device)."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import base_url_host
from .const import CONF_URL, DOMAIN
from .coordinator import WarrackerCoordinator


class WarrackerEntity(CoordinatorEntity[WarrackerCoordinator]):
    """Account-level entity."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: WarrackerCoordinator) -> None:
        super().__init__(coordinator)

    @property
    def device_info(self) -> DeviceInfo:
        base_url: str = self.coordinator.config_entry.data.get(CONF_URL, "")
        host = base_url_host(base_url)
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.config_entry.entry_id)},
            name=f"Warracker ({host})",
            manufacturer="Warracker",
            model="Warranty tracker",
            sw_version=self.coordinator.server_version,
            # The device stands for a server, not hardware: Home Assistant then
            # labels sw_version as "Version" instead of "Firmware".
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=base_url,
        )
