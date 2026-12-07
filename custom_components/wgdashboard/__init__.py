"""The WGDashboard integration."""

from collections.abc import Mapping
from typing import Any

from aiowgdashboard import WGDashboardClient
from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .coordinator import WGDashboardConfigEntry, WGDashboardCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR, Platform.SWITCH]


def create_client(hass: HomeAssistant, data: Mapping[str, Any]) -> WGDashboardClient:
    """Create a WGDashboard client from config entry data."""
    return WGDashboardClient(
        data[CONF_URL],
        data[CONF_API_KEY],
        session=async_get_clientsession(hass, verify_ssl=data[CONF_VERIFY_SSL]),
    )


async def async_setup_entry(hass: HomeAssistant, entry: WGDashboardConfigEntry) -> bool:
    """Set up WGDashboard from a config entry."""
    coordinator = WGDashboardCoordinator(hass, entry, create_client(hass, entry.data))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: WGDashboardConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
