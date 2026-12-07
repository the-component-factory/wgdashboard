"""Diagnostics support for the WGDashboard integration."""

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.core import HomeAssistant

from .coordinator import WGDashboardConfigEntry

TO_REDACT = {
    CONF_API_KEY,
    CONF_URL,
    "address",
    "allowed_ip",
    "endpoint",
    "id",
    "public_key",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: WGDashboardConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    return {
        "entry_data": async_redact_data(entry.data, TO_REDACT),
        "version": coordinator.version,
        "configurations": [
            async_redact_data(
                {
                    "configuration": asdict(data.configuration),
                    "peers": [
                        asdict(peer) | {"restricted": peer.id in data.restricted}
                        for peer in data.peers.values()
                    ],
                },
                TO_REDACT,
            )
            for data in coordinator.data.values()
        ],
    }
