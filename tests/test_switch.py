"""Tests for the WGDashboard switch platform."""

from dataclasses import replace
from unittest.mock import AsyncMock, patch

from aiowgdashboard import ConfigurationInfo, WGDashboardError
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    Platform,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from syrupy.assertion import SnapshotAssertion

from . import setup_integration
from .conftest import LAPTOP_ID, TABLET_ID

CONFIGURATION_ENTITY_ID = "switch.wg0"


@pytest.mark.usefixtures("mock_wgdashboard_client")
async def test_entities(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
    snapshot: SnapshotAssertion,
) -> None:
    """Test the switch entities."""
    with patch("custom_components.wgdashboard.PLATFORMS", [Platform.SWITCH]):
        await setup_integration(hass, mock_config_entry)
    await snapshot_platform(hass, entity_registry, snapshot, mock_config_entry.entry_id)


async def test_turn_off_configuration(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_wgdashboard_client: AsyncMock,
) -> None:
    """Test that turning off an up interface toggles it."""
    await setup_integration(hass, mock_config_entry)
    await hass.services.async_call(
        SWITCH_DOMAIN,
        SERVICE_TURN_OFF,
        {ATTR_ENTITY_ID: CONFIGURATION_ENTITY_ID},
        blocking=True,
    )
    mock_wgdashboard_client.toggle_configuration.assert_awaited_once_with("wg0")


async def test_turn_on_configuration_that_is_on(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_wgdashboard_client: AsyncMock,
) -> None:
    """Test that turning on an up interface does not toggle it."""
    await setup_integration(hass, mock_config_entry)
    await hass.services.async_call(
        SWITCH_DOMAIN,
        SERVICE_TURN_ON,
        {ATTR_ENTITY_ID: CONFIGURATION_ENTITY_ID},
        blocking=True,
    )
    mock_wgdashboard_client.toggle_configuration.assert_not_awaited()


async def test_turn_on_configuration(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_wgdashboard_client: AsyncMock,
    configuration_info: ConfigurationInfo,
) -> None:
    """Test that turning on a down interface toggles it."""
    down = replace(
        configuration_info,
        configuration=replace(configuration_info.configuration, status=False),
    )
    mock_wgdashboard_client.get_configuration_info.return_value = down
    await setup_integration(hass, mock_config_entry)
    assert hass.states.get(CONFIGURATION_ENTITY_ID).state == "off"
    await hass.services.async_call(
        SWITCH_DOMAIN,
        SERVICE_TURN_ON,
        {ATTR_ENTITY_ID: CONFIGURATION_ENTITY_ID},
        blocking=True,
    )
    mock_wgdashboard_client.toggle_configuration.assert_awaited_once_with("wg0")


async def test_configuration_error(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_wgdashboard_client: AsyncMock,
) -> None:
    """Test that a failed toggle raises a translated error."""
    mock_wgdashboard_client.toggle_configuration.side_effect = WGDashboardError
    await setup_integration(hass, mock_config_entry)
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            SWITCH_DOMAIN,
            SERVICE_TURN_OFF,
            {ATTR_ENTITY_ID: CONFIGURATION_ENTITY_ID},
            blocking=True,
        )
    assert err.value.translation_key == "command_failed"


@pytest.mark.parametrize(
    ("entity_id", "service", "method", "peer_id"),
    [
        pytest.param(
            "switch.laptop_access",
            SERVICE_TURN_OFF,
            "restrict_peers",
            LAPTOP_ID,
            id="restrict",
        ),
        pytest.param(
            "switch.10_0_0_4_32_access",
            SERVICE_TURN_ON,
            "allow_access_peers",
            TABLET_ID,
            id="allow",
        ),
    ],
)
async def test_peer_access(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_wgdashboard_client: AsyncMock,
    entity_id: str,
    service: str,
    method: str,
    peer_id: str,
) -> None:
    """Test restricting and allowing a peer."""
    await setup_integration(hass, mock_config_entry)
    await hass.services.async_call(
        SWITCH_DOMAIN, service, {ATTR_ENTITY_ID: entity_id}, blocking=True
    )
    getattr(mock_wgdashboard_client, method).assert_awaited_once_with("wg0", [peer_id])


async def test_peer_access_error(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_wgdashboard_client: AsyncMock,
) -> None:
    """Test that a failed restrict raises a translated error."""
    mock_wgdashboard_client.restrict_peers.side_effect = WGDashboardError
    await setup_integration(hass, mock_config_entry)
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            SWITCH_DOMAIN,
            SERVICE_TURN_OFF,
            {ATTR_ENTITY_ID: "switch.laptop_access"},
            blocking=True,
        )
    assert err.value.translation_key == "command_failed"
