"""Tests for the WGDashboard integration setup."""

from dataclasses import replace
from datetime import timedelta
from unittest.mock import AsyncMock

from aiowgdashboard import (
    ConfigurationInfo,
    WGDashboardAuthenticationError,
    WGDashboardConnectionError,
)
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from syrupy.assertion import SnapshotAssertion

from custom_components.wgdashboard.const import DOMAIN

from . import setup_integration
from .conftest import PHONE_ID


async def _poll(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    freezer.tick(timedelta(seconds=30))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


@pytest.mark.usefixtures("mock_wgdashboard_client")
async def test_setup_and_unload(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test setting up and unloading the integration."""
    await setup_integration(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.LOADED

    await hass.config_entries.async_unload(mock_config_entry.entry_id)
    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED


@pytest.mark.usefixtures("mock_wgdashboard_client")
async def test_devices(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
    snapshot: SnapshotAssertion,
) -> None:
    """Test the devices of WGDashboard, the configuration and the peers."""
    await setup_integration(hass, mock_config_entry)
    devices = dr.async_entries_for_config_entry(
        device_registry, mock_config_entry.entry_id
    )
    by_id = {device.id: device for device in devices}
    assert (
        sorted(
            (
                device.name,
                device.model,
                by_id[device.via_device_id].name if device.via_device_id else None,
            )
            for device in devices
        )
        == snapshot
    )


@pytest.mark.parametrize(
    ("method", "exception", "state"),
    [
        pytest.param(
            "get_version",
            WGDashboardConnectionError,
            ConfigEntryState.SETUP_RETRY,
            id="version_offline",
        ),
        pytest.param(
            "get_version",
            WGDashboardAuthenticationError,
            ConfigEntryState.SETUP_ERROR,
            id="version_invalid_auth",
        ),
        pytest.param(
            "get_configurations",
            WGDashboardConnectionError,
            ConfigEntryState.SETUP_RETRY,
            id="configurations_offline",
        ),
        pytest.param(
            "get_configuration_info",
            WGDashboardAuthenticationError,
            ConfigEntryState.SETUP_ERROR,
            id="configuration_info_invalid_auth",
        ),
    ],
)
async def test_setup_errors(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_wgdashboard_client: AsyncMock,
    method: str,
    exception: type[Exception],
    state: ConfigEntryState,
) -> None:
    """Test that setup retries when offline and stops on a rejected key."""
    getattr(mock_wgdashboard_client, method).side_effect = exception
    await setup_integration(hass, mock_config_entry)
    assert mock_config_entry.state is state


async def test_update_invalid_auth_starts_reauth(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_wgdashboard_client: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that a rejected API key during an update starts a reauth flow."""
    await setup_integration(hass, mock_config_entry)
    mock_wgdashboard_client.get_configurations.side_effect = (
        WGDashboardAuthenticationError
    )
    await _poll(hass, freezer)

    flows = hass.config_entries.flow.async_progress()
    assert len(flows) == 1
    assert flows[0]["context"]["source"] == SOURCE_REAUTH
    assert flows[0]["context"]["entry_id"] == mock_config_entry.entry_id


async def test_dynamic_and_stale_peers(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_wgdashboard_client: AsyncMock,
    configuration_info: ConfigurationInfo,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that removed peers lose their device and returning peers get it back."""
    await setup_integration(hass, mock_config_entry)
    phone_device = f"{mock_config_entry.entry_id}_wg0_{PHONE_ID}"
    assert device_registry.async_get_device_by_identifier(
        (DOMAIN, phone_device), mock_config_entry.entry_id
    )

    without_phone = replace(
        configuration_info,
        peers=[peer for peer in configuration_info.peers if peer.id != PHONE_ID],
    )
    mock_wgdashboard_client.get_configuration_info.return_value = without_phone
    await _poll(hass, freezer)
    assert not device_registry.async_get_device_by_identifier(
        (DOMAIN, phone_device), mock_config_entry.entry_id
    )
    assert hass.states.get("binary_sensor.phone_connected") is None
    assert hass.states.get("binary_sensor.laptop_connected")

    mock_wgdashboard_client.get_configuration_info.return_value = configuration_info
    await _poll(hass, freezer)
    assert device_registry.async_get_device_by_identifier(
        (DOMAIN, phone_device), mock_config_entry.entry_id
    )
    assert hass.states.get("binary_sensor.phone_connected").state == "on"


async def test_stale_configuration(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_wgdashboard_client: AsyncMock,
    device_registry: dr.DeviceRegistry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that a removed configuration loses its devices."""
    await setup_integration(hass, mock_config_entry)
    mock_wgdashboard_client.get_configurations.return_value = []
    await _poll(hass, freezer)
    devices = dr.async_entries_for_config_entry(
        device_registry, mock_config_entry.entry_id
    )
    assert [device.name for device in devices] == ["192.168.1.2"]
    assert hass.states.get("switch.wg0") is None
