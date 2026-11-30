"""Tests for the Warracker config and options flows."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant import config_entries
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.warracker.const import (
    CONF_CURRENCY_CODE,
    CONF_INCLUDE_ARCHIVED,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_URL,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
    DOMAIN,
)
from custom_components.warracker.exceptions import (
    WarrackerAuthError,
    WarrackerConnectionError,
    WarrackerRateLimitError,
    WarrackerSignInDisabledError,
)

from .conftest import MOCK_CONFIG, MOCK_USER

USER_INPUT = {
    CONF_URL: "http://192.168.1.32",
    CONF_USERNAME: "tester",
    CONF_PASSWORD: "secret",
    CONF_VERIFY_SSL: True,
}


def _patch_api():
    return patch(
        "custom_components.warracker.config_flow.WarrackerApi",
        autospec=True,
    )


async def test_user_flow_success(
    hass: HomeAssistant, mock_setup_entry: AsyncMock
) -> None:
    with _patch_api() as api_cls:
        instance = api_cls.return_value
        instance.async_validate = AsyncMock(return_value=MOCK_USER)
        instance.async_close = AsyncMock(return_value=None)

        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {}

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Warracker (192.168.1.32)"
    assert result["data"] == MOCK_CONFIG
    assert result["result"].unique_id == "warracker_192_168_1_32_1"


async def test_user_flow_strips_api_suffix(
    hass: HomeAssistant, mock_setup_entry: AsyncMock
) -> None:
    with _patch_api() as api_cls:
        instance = api_cls.return_value
        instance.async_validate = AsyncMock(return_value=MOCK_USER)
        instance.async_close = AsyncMock(return_value=None)

        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {**USER_INPUT, CONF_URL: "192.168.1.32/api/"}
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_URL] == "http://192.168.1.32"


async def test_user_flow_invalid_auth(
    hass: HomeAssistant, mock_setup_entry: AsyncMock
) -> None:
    with _patch_api() as api_cls:
        instance = api_cls.return_value
        instance.async_validate = AsyncMock(side_effect=WarrackerAuthError("bad"))
        instance.async_close = AsyncMock(return_value=None)

        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_user_flow_cannot_connect(
    hass: HomeAssistant, mock_setup_entry: AsyncMock
) -> None:
    with _patch_api() as api_cls:
        instance = api_cls.return_value
        instance.async_validate = AsyncMock(
            side_effect=WarrackerConnectionError("refused")
        )
        instance.async_close = AsyncMock(return_value=None)

        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_flow_oidc_only(
    hass: HomeAssistant, mock_setup_entry: AsyncMock
) -> None:
    with _patch_api() as api_cls:
        instance = api_cls.return_value
        instance.async_validate = AsyncMock(
            side_effect=WarrackerSignInDisabledError("Local sign-in is disabled")
        )
        instance.async_close = AsyncMock(return_value=None)

        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "single_sign_on_only"}


async def test_user_flow_rate_limited(
    hass: HomeAssistant, mock_setup_entry: AsyncMock
) -> None:
    with _patch_api() as api_cls:
        instance = api_cls.return_value
        instance.async_validate = AsyncMock(
            side_effect=WarrackerRateLimitError("too many", retry_after=300)
        )
        instance.async_close = AsyncMock(return_value=None)

        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "rate_limited"}


async def test_user_flow_already_configured(
    hass: HomeAssistant, mock_setup_entry: AsyncMock
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        unique_id="warracker_192_168_1_32_1",
    )
    entry.add_to_hass(hass)

    with _patch_api() as api_cls:
        instance = api_cls.return_value
        instance.async_validate = AsyncMock(return_value=MOCK_USER)
        instance.async_close = AsyncMock(return_value=None)

        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth_flow(hass: HomeAssistant, mock_setup_entry: AsyncMock) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        unique_id="warracker_192_168_1_32_1",
    )
    entry.add_to_hass(hass)

    with _patch_api() as api_cls:
        instance = api_cls.return_value
        instance.async_validate = AsyncMock(return_value=MOCK_USER)
        instance.async_close = AsyncMock(return_value=None)

        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_REAUTH, "entry_id": entry.entry_id},
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "reauth_confirm"

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_PASSWORD: "new-secret", CONF_VERIFY_SSL: True},
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_PASSWORD] == "new-secret"


async def test_reconfigure_flow(
    hass: HomeAssistant, mock_setup_entry: AsyncMock
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG,
        unique_id="warracker_192_168_1_32_1",
    )
    entry.add_to_hass(hass)

    with _patch_api() as api_cls:
        instance = api_cls.return_value
        instance.async_validate = AsyncMock(return_value=MOCK_USER)
        instance.async_close = AsyncMock(return_value=None)

        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={
                "source": config_entries.SOURCE_RECONFIGURE,
                "entry_id": entry.entry_id,
            },
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "reconfigure"

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {**USER_INPUT, CONF_URL: "http://warracker.lan"},
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_URL] == "http://warracker.lan"


async def test_options_flow(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, data=MOCK_CONFIG, unique_id="warracker_192_168_1_32_1"
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_SCAN_INTERVAL: 30,
            CONF_CURRENCY_CODE: "eur",
            CONF_INCLUDE_ARCHIVED: True,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {
        CONF_SCAN_INTERVAL: 30,
        CONF_CURRENCY_CODE: "EUR",
        CONF_INCLUDE_ARCHIVED: True,
    }


async def test_options_flow_invalid_currency(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, data=MOCK_CONFIG, unique_id="warracker_192_168_1_32_1"
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_SCAN_INTERVAL: 30,
            CONF_CURRENCY_CODE: "EURO",
            CONF_INCLUDE_ARCHIVED: False,
        },
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_CURRENCY_CODE: "invalid_currency"}
