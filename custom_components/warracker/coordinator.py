"""DataUpdateCoordinator for Warracker (JWT login + one statistics call)."""

from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Any, TypedDict

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import WarrackerApi
from .const import (
    CONF_CURRENCY_CODE,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_URL,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
    CURRENCY_SYMBOL_TO_CODE,
    DEFAULT_CURRENCY_SYMBOL,
    DEFAULT_EXPIRING_SOON_DAYS,
    DEFAULT_SCAN_INTERVAL_MINUTES,
    DOMAIN,
    NEXT_WARRANTIES_LIMIT,
)
from .exceptions import (
    WarrackerAuthError,
    WarrackerConnectionError,
    WarrackerError,
    WarrackerRateLimitError,
    WarrackerSignInDisabledError,
)

_LOGGER = logging.getLogger(__name__)


class Warranty(TypedDict, total=False):
    """One warranty, normalized for the entity layer."""

    id: int
    product_name: str
    expiration_date: date | None
    purchase_date: date | None
    purchase_price: float | None
    currency: str | None
    vendor: str | None
    warranty_type: str | None
    model_number: str | None
    notes: str | None
    product_url: str | None
    is_lifetime: bool
    is_archived: bool
    is_voided: bool
    tags: list[str]


class WarrackerData(TypedDict):
    """Everything the platforms read in one poll."""

    total: int
    active: int
    expired: int
    expiring_soon: int
    archived: int
    voided: int
    total_value: float | None
    currency_code: str | None
    expiring_soon_days: int
    expiring_within_90_days: int
    warranties: list[Warranty]
    next_expirations: list[Warranty]
    next_expiration_date: date | None
    days_to_next_expiration: int | None
    server_version: str | None


def _parse_date(value: Any) -> date | None:
    if not value:
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        _LOGGER.debug("Unparseable date from Warracker: %s", value)
        return None


def _parse_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _parse_warranty(raw: dict[str, Any]) -> Warranty:
    return Warranty(
        id=_parse_int(raw.get("id")),
        product_name=str(raw.get("product_name") or ""),
        expiration_date=_parse_date(raw.get("expiration_date")),
        purchase_date=_parse_date(raw.get("purchase_date")),
        purchase_price=_parse_float(raw.get("purchase_price")),
        currency=raw.get("currency"),
        vendor=raw.get("vendor"),
        warranty_type=raw.get("warranty_type"),
        model_number=raw.get("model_number"),
        notes=raw.get("notes"),
        product_url=raw.get("product_url"),
        is_lifetime=bool(raw.get("is_lifetime")),
        is_archived=bool(raw.get("is_archived")),
        is_voided=bool(raw.get("is_voided")),
        tags=[
            str(tag["name"])
            for tag in raw.get("tags") or []
            if isinstance(tag, dict) and tag.get("name")
        ],
    )


def has_expiry_date(warranty: Warranty) -> bool:
    """Whether the warranty carries a live expiry date worth surfacing."""
    return bool(
        warranty.get("expiration_date")
        and not warranty.get("is_lifetime")
        and not warranty.get("is_voided")
    )


class WarrackerCoordinator(DataUpdateCoordinator[WarrackerData]):
    """Poll /api/statistics once per cycle; it already carries every warranty."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        minutes = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MINUTES)
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(minutes=minutes),
            always_update=False,
        )
        data = entry.data
        self.api = WarrackerApi(
            base_url=data[CONF_URL],
            username=data[CONF_USERNAME],
            password=data[CONF_PASSWORD],
            verify_ssl=data.get(CONF_VERIFY_SSL, True),
        )
        self._preferences: dict[str, Any] | None = None
        self.server_version: str | None = None

    async def _async_login(self) -> None:
        try:
            await self.api.async_login()
        except WarrackerSignInDisabledError as err:
            raise ConfigEntryAuthFailed(
                f"Warracker accepts single sign-on only: {err}"
            ) from err
        except WarrackerRateLimitError as err:
            raise UpdateFailed(f"Warracker rate limit: {err}") from err
        except WarrackerAuthError as err:
            raise ConfigEntryAuthFailed(f"Warracker login failed: {err}") from err
        except WarrackerConnectionError as err:
            raise UpdateFailed(f"Warracker connection failed: {err}") from err
        except WarrackerError as err:
            raise UpdateFailed(f"Warracker login failed: {err}") from err

    async def _async_statistics(self) -> dict[str, Any]:
        try:
            if not self.api.token:
                await self._async_login()
            return await self.api.async_get_statistics()
        except WarrackerAuthError:
            # The 24h token expired or was revoked by a password change:
            # log in again once with the stored credentials.
            await self._async_login()
            try:
                return await self.api.async_get_statistics()
            except WarrackerAuthError as err:
                raise ConfigEntryAuthFailed(
                    f"Warracker refuses the stored credentials: {err}"
                ) from err
            except WarrackerConnectionError as err:
                raise UpdateFailed(f"Warracker connection failed: {err}") from err
            except WarrackerError as err:
                raise UpdateFailed(f"Warracker request failed: {err}") from err
        except WarrackerConnectionError as err:
            raise UpdateFailed(f"Warracker connection failed: {err}") from err
        except WarrackerError as err:
            raise UpdateFailed(f"Warracker request failed: {err}") from err

    async def _async_preferences(self) -> dict[str, Any]:
        if self._preferences is not None:
            return self._preferences
        try:
            self._preferences = await self.api.async_get_preferences()
        except WarrackerAuthError as err:
            raise ConfigEntryAuthFailed(f"Warracker rejects the token: {err}") from err
        except WarrackerError as err:
            # Preferences are nice to have: fall back to defaults, retry next poll.
            _LOGGER.debug("Could not read Warracker preferences: %s", err)
            return {}
        return self._preferences

    def _currency_code(self, preferences: dict[str, Any]) -> str | None:
        override = (self.config_entry.options.get(CONF_CURRENCY_CODE) or "").strip()
        if override:
            return override.upper()
        symbol = preferences.get("currency_symbol") or DEFAULT_CURRENCY_SYMBOL
        return CURRENCY_SYMBOL_TO_CODE.get(str(symbol))

    async def _async_update_data(self) -> WarrackerData:
        statistics = await self._async_statistics()
        preferences = await self._async_preferences()

        # Read once: the release only changes when the container is upgraded,
        # and retrying keeps the device's software version from staying empty
        # when the about page was unreachable at startup.
        if self.server_version is None:
            self.server_version = await self.api.async_get_server_version()

        warranties = [
            _parse_warranty(raw)
            for raw in statistics.get("all_warranties") or []
            if isinstance(raw, dict)
        ]

        today = dt_util.now().date()
        upcoming = sorted(
            (
                warranty
                for warranty in warranties
                if has_expiry_date(warranty)
                and not warranty.get("is_archived")
                and warranty["expiration_date"] >= today  # type: ignore[operator]
            ),
            key=lambda warranty: (
                warranty["expiration_date"],
                warranty.get("product_name") or "",
            ),
        )
        next_expiration_date = upcoming[0]["expiration_date"] if upcoming else None

        timeline = statistics.get("timeline") or []
        expiring_within_90_days = sum(
            _parse_int(entry.get("count"))
            for entry in timeline
            if isinstance(entry, dict)
        )

        expiring_soon_days = (
            _parse_int(preferences.get("expiring_soon_days"))
            or DEFAULT_EXPIRING_SOON_DAYS
        )

        return WarrackerData(
            total=_parse_int(statistics.get("total")),
            active=_parse_int(statistics.get("active")),
            expired=_parse_int(statistics.get("expired")),
            expiring_soon=_parse_int(statistics.get("expiring_soon")),
            archived=_parse_int(statistics.get("archived")),
            voided=_parse_int(statistics.get("voided")),
            total_value=_parse_float(statistics.get("total_value")),
            currency_code=self._currency_code(preferences),
            expiring_soon_days=expiring_soon_days,
            expiring_within_90_days=expiring_within_90_days,
            warranties=warranties,
            next_expirations=upcoming[:NEXT_WARRANTIES_LIMIT],
            next_expiration_date=next_expiration_date,
            days_to_next_expiration=(
                (next_expiration_date - today).days if next_expiration_date else None
            ),
            server_version=self.server_version,
        )
