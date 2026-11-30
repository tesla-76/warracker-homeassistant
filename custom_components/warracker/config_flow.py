"""Config flow for Warracker (username/password, JWT bearer)."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .api import WarrackerApi, base_url_host, normalize_base_url
from .const import (
    CONF_CURRENCY_CODE,
    CONF_INCLUDE_ARCHIVED,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_URL,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
    DEFAULT_SCAN_INTERVAL_MINUTES,
    DOMAIN,
    MAX_SCAN_INTERVAL_MINUTES,
    MIN_SCAN_INTERVAL_MINUTES,
)
from .exceptions import (
    WarrackerAuthError,
    WarrackerConnectionError,
    WarrackerError,
    WarrackerRateLimitError,
    WarrackerSignInDisabledError,
)

_LOGGER = logging.getLogger(__name__)


def _unique_id_for(base_url: str, user_id: Any) -> str:
    host = base_url_host(base_url).lower().replace(":", "_").replace(".", "_")
    return f"warracker_{host}_{user_id}"


def _user_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    values = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_URL, default=values.get(CONF_URL, "http://")
            ): selector.TextSelector(
                selector.TextSelectorConfig(
                    type=selector.TextSelectorType.URL,
                )
            ),
            vol.Required(
                CONF_USERNAME, default=values.get(CONF_USERNAME, "")
            ): selector.TextSelector(),
            vol.Required(
                CONF_PASSWORD, default=values.get(CONF_PASSWORD, "")
            ): selector.TextSelector(
                selector.TextSelectorConfig(
                    type=selector.TextSelectorType.PASSWORD,
                )
            ),
            vol.Optional(
                CONF_VERIFY_SSL, default=values.get(CONF_VERIFY_SSL, True)
            ): selector.BooleanSelector(),
        }
    )


def _reauth_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    values = defaults or {}
    return vol.Schema(
        {
            vol.Required(CONF_PASSWORD): selector.TextSelector(
                selector.TextSelectorConfig(
                    type=selector.TextSelectorType.PASSWORD,
                )
            ),
            vol.Optional(
                CONF_VERIFY_SSL, default=values.get(CONF_VERIFY_SSL, True)
            ): selector.BooleanSelector(),
        }
    )


async def _validate(
    base_url: str, username: str, password: str, verify_ssl: bool
) -> dict[str, Any]:
    """Log in and probe an authenticated endpoint. Returns the user object."""
    api = WarrackerApi(
        base_url=base_url,
        username=username,
        password=password,
        verify_ssl=verify_ssl,
    )
    try:
        return await api.async_validate(username, password)
    finally:
        await api.async_close()


def _error_key(err: Exception) -> str:
    if isinstance(err, WarrackerSignInDisabledError):
        return "single_sign_on_only"
    if isinstance(err, WarrackerRateLimitError):
        return "rate_limited"
    if isinstance(err, WarrackerAuthError):
        return "invalid_auth"
    if isinstance(err, WarrackerConnectionError):
        return "cannot_connect"
    if isinstance(err, WarrackerError):
        return "unknown"
    return "unknown"


class WarrackerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Warracker."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            url = normalize_base_url(user_input[CONF_URL])
            username = user_input[CONF_USERNAME].strip()
            try:
                user = await _validate(
                    url,
                    username,
                    user_input[CONF_PASSWORD],
                    user_input.get(CONF_VERIFY_SSL, True),
                )
            except WarrackerError as err:
                _LOGGER.debug("Warracker validation failed: %s", err)
                errors["base"] = _error_key(err)
            else:
                if not user.get("id"):
                    errors["base"] = "unknown"
                else:
                    await self.async_set_unique_id(_unique_id_for(url, user["id"]))
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(
                        title=f"Warracker ({base_url_host(url)})",
                        data={
                            CONF_URL: url,
                            CONF_USERNAME: username,
                            CONF_PASSWORD: user_input[CONF_PASSWORD],
                            CONF_VERIFY_SSL: user_input.get(CONF_VERIFY_SSL, True),
                        },
                    )

        return self.async_show_form(
            step_id="user",
            data_schema=_user_schema(user_input),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                await _validate(
                    entry.data[CONF_URL],
                    entry.data[CONF_USERNAME],
                    user_input[CONF_PASSWORD],
                    user_input.get(CONF_VERIFY_SSL, True),
                )
            except WarrackerError as err:
                _LOGGER.debug("Warracker reauth failed: %s", err)
                errors["base"] = _error_key(err)
            else:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                        CONF_VERIFY_SSL: user_input.get(CONF_VERIFY_SSL, True),
                    },
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=_reauth_schema(entry.data),
            errors=errors,
            description_placeholders={CONF_USERNAME: entry.data[CONF_USERNAME]},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            url = normalize_base_url(user_input[CONF_URL])
            username = user_input[CONF_USERNAME].strip()
            self._async_abort_entries_match({CONF_URL: url, CONF_USERNAME: username})
            try:
                user = await _validate(
                    url,
                    username,
                    user_input[CONF_PASSWORD],
                    user_input.get(CONF_VERIFY_SSL, True),
                )
            except WarrackerError as err:
                _LOGGER.debug("Warracker reconfigure failed: %s", err)
                errors["base"] = _error_key(err)
            else:
                if not user.get("id"):
                    errors["base"] = "unknown"
                else:
                    return self.async_update_reload_and_abort(
                        entry,
                        unique_id=_unique_id_for(url, user["id"]),
                        title=f"Warracker ({base_url_host(url)})",
                        data_updates={
                            CONF_URL: url,
                            CONF_USERNAME: username,
                            CONF_PASSWORD: user_input[CONF_PASSWORD],
                            CONF_VERIFY_SSL: user_input.get(CONF_VERIFY_SSL, True),
                        },
                    )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_user_schema(user_input or dict(entry.data)),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> WarrackerOptionsFlow:
        return WarrackerOptionsFlow()


class WarrackerOptionsFlow(OptionsFlow):
    """Polling interval, currency override, archived warranties."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        options = self.config_entry.options

        if user_input is not None:
            currency = (user_input.get(CONF_CURRENCY_CODE) or "").strip().upper()
            if currency and (len(currency) != 3 or not currency.isalpha()):
                errors[CONF_CURRENCY_CODE] = "invalid_currency"
            else:
                return self.async_create_entry(
                    data={
                        CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL],
                        CONF_CURRENCY_CODE: currency,
                        CONF_INCLUDE_ARCHIVED: user_input[CONF_INCLUDE_ARCHIVED],
                    }
                )

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_SCAN_INTERVAL,
                    default=options.get(
                        CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MINUTES
                    ),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL_MINUTES,
                        max=MAX_SCAN_INTERVAL_MINUTES,
                        step=1,
                        unit_of_measurement="min",
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
                vol.Optional(
                    CONF_CURRENCY_CODE,
                    default=options.get(CONF_CURRENCY_CODE, ""),
                ): selector.TextSelector(),
                vol.Optional(
                    CONF_INCLUDE_ARCHIVED,
                    default=options.get(CONF_INCLUDE_ARCHIVED, False),
                ): selector.BooleanSelector(),
            }
        )

        return self.async_show_form(
            step_id="init",
            data_schema=schema,
            errors=errors,
        )
