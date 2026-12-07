"""Data update coordinator for the WGDashboard integration."""

from dataclasses import dataclass
from datetime import timedelta

from aiowgdashboard import (
    Configuration,
    Peer,
    WGDashboardAuthenticationError,
    WGDashboardClient,
    WGDashboardError,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, LOGGER

# The protocol names that WGDashboard uses.
PROTOCOLS = {"wg": "WireGuard", "awg": "AmneziaWG"}

type WGDashboardConfigEntry = ConfigEntry[WGDashboardCoordinator]


@dataclass(frozen=True)
class ConfigurationData:
    """A configuration with its peers."""

    configuration: Configuration
    peers: dict[str, Peer]
    # The IDs of the peers that WGDashboard restricted.
    restricted: set[str]


def configuration_device_id(entry: WGDashboardConfigEntry, name: str) -> str:
    """Return the device identifier of a configuration."""
    return f"{entry.entry_id}_{name}"


def peer_device_id(entry: WGDashboardConfigEntry, name: str, peer_id: str) -> str:
    """Return the device identifier of a peer of a configuration."""
    return f"{entry.entry_id}_{name}_{peer_id}"


class WGDashboardCoordinator(DataUpdateCoordinator[dict[str, ConfigurationData]]):
    """Poll the configurations and peers of WGDashboard."""

    config_entry: WGDashboardConfigEntry
    version: str

    def __init__(
        self,
        hass: HomeAssistant,
        entry: WGDashboardConfigEntry,
        client: WGDashboardClient,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            # WGDashboard reads the peer state from WireGuard every 10 seconds.
            update_interval=timedelta(seconds=30),
        )
        self.client = client

    async def _async_setup(self) -> None:
        try:
            self.version = await self.client.get_version()
        except WGDashboardAuthenticationError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="invalid_auth"
            ) from err
        except WGDashboardError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN, translation_key="update_failed"
            ) from err
        entry = self.config_entry
        dr.async_get(self.hass).async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="WGDashboard",
            model="WGDashboard",
            sw_version=self.version,
            entry_type=dr.DeviceEntryType.SERVICE,
            configuration_url=entry.data[CONF_URL],
        )

    async def _async_update_data(self) -> dict[str, ConfigurationData]:
        try:
            configurations = await self.client.get_configurations()
            infos = [
                await self.client.get_configuration_info(configuration.name)
                for configuration in configurations
            ]
        except WGDashboardAuthenticationError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="invalid_auth"
            ) from err
        except WGDashboardError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN, translation_key="update_failed"
            ) from err
        data = {
            info.configuration.name: ConfigurationData(
                configuration=info.configuration,
                peers={peer.id: peer for peer in [*info.peers, *info.restricted_peers]},
                restricted={peer.id for peer in info.restricted_peers},
            )
            for info in infos
        }
        self._async_update_devices(data)
        return data

    def _async_update_devices(self, data: dict[str, ConfigurationData]) -> None:
        """Register the devices of new items and remove the stale devices.

        A device must exist before another device can link to it, so this
        registers the devices before the entities refer to them.
        """
        entry = self.config_entry
        device_registry = dr.async_get(self.hass)
        dashboard_device_id = dr.async_get_device_id_by_identifier(
            self.hass, (DOMAIN, entry.entry_id), config_entry_id=entry.entry_id
        )
        known = {entry.entry_id}
        for name, configuration_data in data.items():
            configuration_id = configuration_device_id(entry, name)
            known.add(configuration_id)
            protocol = configuration_data.configuration.protocol
            configuration_device = device_registry.async_get_or_create(
                config_entry_id=entry.entry_id,
                identifiers={(DOMAIN, configuration_id)},
                name=name,
                manufacturer="WGDashboard",
                model=PROTOCOLS.get(protocol, protocol),
                via_device_id=dashboard_device_id,
            )
            for peer in configuration_data.peers.values():
                peer_id = peer_device_id(entry, name, peer.id)
                known.add(peer_id)
                device_registry.async_get_or_create(
                    config_entry_id=entry.entry_id,
                    identifiers={(DOMAIN, peer_id)},
                    # WGDashboard allows peers without a name.
                    name=peer.name or peer.allowed_ip,
                    manufacturer="WGDashboard",
                    model="Peer",
                    via_device_id=configuration_device.id,
                )
        for device in dr.async_entries_for_config_entry(
            device_registry, entry.entry_id
        ):
            if not any(
                identifier[0] == DOMAIN and identifier[1] in known
                for identifier in device.identifiers
            ):
                device_registry.async_update_device(
                    device.id, remove_config_entry_id=entry.entry_id
                )
