"""Base entities for the WGDashboard integration."""

from collections.abc import Callable, Iterable

from aiowgdashboard import Configuration, Peer
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import (
    WGDashboardConfigEntry,
    WGDashboardCoordinator,
    configuration_device_id,
    peer_device_id,
)


class WGDashboardConfigurationEntity(CoordinatorEntity[WGDashboardCoordinator]):
    """Base class for the entities of a configuration."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: WGDashboardCoordinator, configuration: str, key: str
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.configuration_name = configuration
        entry = coordinator.config_entry
        device_id = configuration_device_id(entry, configuration)
        self._attr_unique_id = f"{device_id}_{key}"
        # The coordinator registers the device.
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, device_id)})

    @property
    def available(self) -> bool:
        """Return if the configuration still exists."""
        return super().available and self.configuration_name in self.coordinator.data

    @property
    def configuration(self) -> Configuration:
        """Return the configuration."""
        return self.coordinator.data[self.configuration_name].configuration


class WGDashboardPeerEntity(CoordinatorEntity[WGDashboardCoordinator]):
    """Base class for the entities of a peer."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: WGDashboardCoordinator,
        configuration: str,
        peer_id: str,
        key: str,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.configuration_name = configuration
        self.peer_id = peer_id
        entry = coordinator.config_entry
        device_id = peer_device_id(entry, configuration, peer_id)
        self._attr_unique_id = f"{device_id}_{key}"
        # The coordinator registers the device.
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, device_id)})

    @property
    def available(self) -> bool:
        """Return if the peer still exists."""
        data = self.coordinator.data.get(self.configuration_name)
        return super().available and data is not None and self.peer_id in data.peers

    @property
    def peer(self) -> Peer:
        """Return the peer."""
        return self.coordinator.data[self.configuration_name].peers[self.peer_id]


def async_add_dynamic_entities(
    entry: WGDashboardConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    configuration_entities: Callable[[str], Iterable[Entity]],
    peer_entities: Callable[[str, str], Iterable[Entity]],
) -> None:
    """Add the entities of new configurations and peers after each update."""
    coordinator = entry.runtime_data
    known_configurations: set[str] = set()
    known_peers: set[tuple[str, str]] = set()

    @callback
    def _add_new_entities() -> None:
        # The coordinator removes the devices of removed configurations and
        # peers with their entities. Forget them, so they come back if they
        # return.
        known_configurations.intersection_update(coordinator.data)
        known_peers.intersection_update(
            (name, peer_id)
            for name, data in coordinator.data.items()
            for peer_id in data.peers
        )
        entities: list[Entity] = []
        for name, data in coordinator.data.items():
            if name not in known_configurations:
                known_configurations.add(name)
                entities.extend(configuration_entities(name))
            for peer_id in data.peers:
                if (name, peer_id) not in known_peers:
                    known_peers.add((name, peer_id))
                    entities.extend(peer_entities(name, peer_id))
        if entities:
            async_add_entities(entities)

    _add_new_entities()
    entry.async_on_unload(coordinator.async_add_listener(_add_new_entities))
