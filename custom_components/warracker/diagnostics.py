"""Diagnostics for Warracker (credentials and token redacted)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import TO_REDACT
from .coordinator import WarrackerCoordinator


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry[WarrackerCoordinator]
) -> dict[str, Any]:
    coordinator = entry.runtime_data
    data = coordinator.data or {}
    return {
        "entry": {
            "title": entry.title,
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": dict(entry.options),
        },
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "server_version": coordinator.server_version,
            "update_interval_seconds": (
                coordinator.update_interval.total_seconds()
                if coordinator.update_interval
                else None
            ),
            "statistics": {
                key: data.get(key)
                for key in (
                    "total",
                    "active",
                    "expiring_soon",
                    "expired",
                    "archived",
                    "voided",
                    "total_value",
                    "currency_code",
                    "expiring_soon_days",
                    "expiring_within_90_days",
                    "days_to_next_expiration",
                )
            }
            | {
                "next_expiration_date": (
                    data["next_expiration_date"].isoformat()
                    if data.get("next_expiration_date")
                    else None
                )
            },
            "warranties_tracked": len(data.get("warranties", [])),
        },
    }
