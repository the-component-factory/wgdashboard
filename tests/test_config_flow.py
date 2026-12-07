"""Tests for the WGDashboard config flow."""

from unittest.mock import AsyncMock

from aiowgdashboard import (
    WGDashboardAuthenticationError,
    WGDashboardConnectionError,
    WGDashboardError,
)
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.wgdashboard.const import CONF_ADVANCED_SETTINGS, DOMAIN

from . import setup_integration
from .conftest import URL

USER_INPUT = {
    CONF_URL: URL,
    CONF_API_KEY: "my-api-key",
    CONF_ADVANCED_SETTINGS: {CONF_VERIFY_SSL: False},
}


@pytest.mark.usefixtures("mock_setup_entry", "mock_wgdashboard_client")
async def test_full_flow(hass: HomeAssistant) -> None:
    """Test the full user flow."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "192.168.1.2"
    assert result["data"] == {
        CONF_URL: URL,
        CONF_API_KEY: "my-api-key",
        CONF_VERIFY_SSL: False,
    }


@pytest.mark.usefixtures("mock_setup_entry", "mock_wgdashboard_client")
async def test_default_verify_ssl(hass: HomeAssistant) -> None:
    """Test that the advanced settings verify the certificate by default."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, CONF_ADVANCED_SETTINGS: {}}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_VERIFY_SSL] is True


@pytest.mark.parametrize(
    ("method", "exception", "error"),
    [
        pytest.param(
            "get_version",
            WGDashboardConnectionError,
            "cannot_connect",
            id="cannot_connect",
        ),
        pytest.param(
            "get_configurations",
            WGDashboardAuthenticationError,
            "invalid_auth",
            id="invalid_auth",
        ),
        pytest.param("get_configurations", WGDashboardError, "unknown", id="unknown"),
    ],
)
@pytest.mark.usefixtures("mock_setup_entry")
async def test_flow_errors(
    hass: HomeAssistant,
    mock_wgdashboard_client: AsyncMock,
    method: str,
    exception: type[Exception],
    error: str,
) -> None:
    """Test that the flow shows an error and can recover."""
    getattr(mock_wgdashboard_client, method).side_effect = exception
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}

    getattr(mock_wgdashboard_client, method).side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.usefixtures("mock_wgdashboard_client")
async def test_already_configured(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test that the same URL cannot be added twice."""
    mock_config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth_flow(
    hass: HomeAssistant,
    mock_wgdashboard_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test entering a new API key after a rejected one."""
    await setup_integration(hass, mock_config_entry)
    result = await mock_config_entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"

    mock_wgdashboard_client.get_configurations.side_effect = (
        WGDashboardAuthenticationError
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "wrong"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}

    mock_wgdashboard_client.get_configurations.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "new-api-key"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert mock_config_entry.data == {
        CONF_URL: URL,
        CONF_API_KEY: "new-api-key",
        CONF_VERIFY_SSL: True,
    }


async def test_reconfigure_flow(
    hass: HomeAssistant,
    mock_wgdashboard_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test changing the URL."""
    await setup_integration(hass, mock_config_entry)
    result = await mock_config_entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    reconfigure_input = {
        CONF_URL: "https://vpn.example.com",
        CONF_ADVANCED_SETTINGS: {CONF_VERIFY_SSL: False},
    }
    mock_wgdashboard_client.get_version.side_effect = WGDashboardConnectionError
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], reconfigure_input
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}

    mock_wgdashboard_client.get_version.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], reconfigure_input
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data == {
        CONF_URL: "https://vpn.example.com",
        CONF_API_KEY: "my-api-key",
        CONF_VERIFY_SSL: False,
    }


@pytest.mark.usefixtures("mock_wgdashboard_client")
async def test_reconfigure_same_url(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test that reconfigure can keep the URL and change the SSL setting."""
    await setup_integration(hass, mock_config_entry)
    result = await mock_config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_URL: URL, CONF_ADVANCED_SETTINGS: {CONF_VERIFY_SSL: False}},
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data[CONF_VERIFY_SSL] is False


@pytest.mark.usefixtures("mock_wgdashboard_client")
async def test_reconfigure_already_configured(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test that reconfigure aborts for the URL of another entry."""
    MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_URL: "http://192.168.1.3:10086",
            CONF_API_KEY: "other",
            CONF_VERIFY_SSL: True,
        },
    ).add_to_hass(hass)
    await setup_integration(hass, mock_config_entry)
    result = await mock_config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_URL: "http://192.168.1.3:10086",
            CONF_ADVANCED_SETTINGS: {CONF_VERIFY_SSL: True},
        },
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
