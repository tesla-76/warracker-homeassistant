"""Calendar platform for Warracker: one all-day event per warranty expiry."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import WarrackerConfigEntry
from .const import CONF_INCLUDE_ARCHIVED
from .coordinator import WarrackerCoordinator, Warranty
from .entity import WarrackerEntity

PARALLEL_UPDATES = 0


class WarrackerCalendar(WarrackerEntity, CalendarEntity):
    """Warranty expirations as all-day events."""

    _attr_translation_key = "warranties"

    def __init__(self, coordinator: WarrackerCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_warranties"

    def _warranties(self) -> list[Warranty]:
        include_archived = self.coordinator.config_entry.options.get(
            CONF_INCLUDE_ARCHIVED, False
        )
        data = self.coordinator.data or {}
        return [
            warranty
            for warranty in data.get("warranties", [])
            if warranty.get("expiration_date")
            and not warranty.get("is_lifetime")
            and not warranty.get("is_voided")
            and (include_archived or not warranty.get("is_archived"))
        ]

    @staticmethod
    def _event(warranty: Warranty) -> CalendarEvent:
        expiration = warranty["expiration_date"]
        assert expiration is not None
        details: list[str] = []
        if warranty.get("vendor"):
            details.append(f"Vendor: {warranty['vendor']}")
        if warranty.get("warranty_type"):
            details.append(f"Type: {warranty['warranty_type']}")
        if warranty.get("model_number"):
            details.append(f"Model: {warranty['model_number']}")
        if warranty.get("tags"):
            details.append(f"Tags: {', '.join(warranty['tags'])}")
        if warranty.get("product_url"):
            details.append(str(warranty["product_url"]))
        return CalendarEvent(
            start=expiration,
            end=expiration + timedelta(days=1),
            summary=warranty.get("product_name") or f"Warranty {warranty.get('id')}",
            description="\n".join(details) or None,
            uid=f"warracker-warranty-{warranty.get('id')}",
            location=warranty.get("vendor") or None,
        )

    @property
    def event(self) -> CalendarEvent | None:
        today = dt_util.now().date()
        upcoming = [
            warranty
            for warranty in self._warranties()
            if warranty["expiration_date"] >= today  # type: ignore[operator]
        ]
        if not upcoming:
            return None
        next_warranty = min(
            upcoming,
            key=lambda warranty: (
                warranty["expiration_date"],
                warranty.get("product_name") or "",
            ),
        )
        return self._event(next_warranty)

    async def async_get_events(
        self,
        hass: HomeAssistant,
        start_date: datetime,
        end_date: datetime,
    ) -> list[CalendarEvent]:
        timezone = start_date.tzinfo
        events: list[CalendarEvent] = []
        for warranty in self._warranties():
            expiration = warranty["expiration_date"]
            if expiration is None:
                continue
            event_start = datetime.combine(expiration, time.min).replace(
                tzinfo=timezone
            )
            event_end = event_start + timedelta(days=1)
            if event_end > start_date and event_start < end_date:
                events.append(self._event(warranty))
        return sorted(events, key=lambda event: (event.start, event.summary))


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WarrackerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities([WarrackerCalendar(coordinator)])
