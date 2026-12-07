"""Binary sensor platform for the WGDashboard integration."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import WGDashboardConfigEntry, WGDashboardCoordinator
from .entity import WGDashboardPeerEntity, async_add_dynamic_entities

# The coordinator does all updates.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WGDashboardConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the WGDashboard binary sensors."""
    coordinator = entry.runtime_data
    async_add_dynamic_entities(
        entry,
        async_add_entities,
        lambda _name: (),
        lambda name, peer_id: (
            WGDashboardPeerConnectedSensor(coordinator, name, peer_id),
        ),
    )


class WGDashboardPeerConnectedSensor(WGDashboardPeerEntity, BinarySensorEntity):
    """On while the latest handshake of the peer is less than 3 minutes old."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_translation_key = "connected"

    def __init__(
        self, coordinator: WGDashboardCoordinator, configuration: str, peer_id: str
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator, configuration, peer_id, "connected")

    @property
    def is_on(self) -> bool:
        """Return if the peer is connected."""
        return self.peer.connected
