"""Sensor platform for the WGDashboard integration."""

from collections.abc import Callable
from dataclasses import dataclass

from aiowgdashboard import Configuration, Peer
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfInformation
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import WGDashboardConfigEntry, WGDashboardCoordinator
from .entity import (
    WGDashboardConfigurationEntity,
    WGDashboardPeerEntity,
    async_add_dynamic_entities,
)

# The coordinator does all updates.
PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class WGDashboardConfigurationSensorDescription(SensorEntityDescription):
    """Describes a sensor of a configuration."""

    value_fn: Callable[[Configuration], float]


@dataclass(frozen=True, kw_only=True)
class WGDashboardPeerSensorDescription(SensorEntityDescription):
    """Describes a sensor of a peer."""

    value_fn: Callable[[Peer], float]


# WGDashboard reports the data amounts from the view of the server, in GiB.
CONFIGURATION_SENSORS = (
    WGDashboardConfigurationSensorDescription(
        key="connected_peers",
        translation_key="connected_peers",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda configuration: configuration.connected_peers,
    ),
    WGDashboardConfigurationSensorDescription(
        key="total_peers",
        translation_key="total_peers",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda configuration: configuration.total_peers,
    ),
    WGDashboardConfigurationSensorDescription(
        key="data_sent",
        translation_key="data_sent",
        value_fn=lambda configuration: configuration.data_usage.sent,
        device_class=SensorDeviceClass.DATA_SIZE,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfInformation.GIBIBYTES,
        suggested_display_precision=2,
    ),
    WGDashboardConfigurationSensorDescription(
        key="data_received",
        translation_key="data_received",
        value_fn=lambda configuration: configuration.data_usage.received,
        device_class=SensorDeviceClass.DATA_SIZE,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfInformation.GIBIBYTES,
        suggested_display_precision=2,
    ),
)

PEER_SENSORS = (
    WGDashboardPeerSensorDescription(
        key="data_sent",
        translation_key="data_sent",
        value_fn=lambda peer: peer.data_sent,
        device_class=SensorDeviceClass.DATA_SIZE,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfInformation.GIBIBYTES,
        suggested_display_precision=2,
    ),
    WGDashboardPeerSensorDescription(
        key="data_received",
        translation_key="data_received",
        value_fn=lambda peer: peer.data_received,
        device_class=SensorDeviceClass.DATA_SIZE,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfInformation.GIBIBYTES,
        suggested_display_precision=2,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WGDashboardConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the WGDashboard sensors."""
    coordinator = entry.runtime_data
    async_add_dynamic_entities(
        entry,
        async_add_entities,
        lambda name: (
            WGDashboardConfigurationSensor(coordinator, name, description)
            for description in CONFIGURATION_SENSORS
        ),
        lambda name, peer_id: (
            WGDashboardPeerSensor(coordinator, name, peer_id, description)
            for description in PEER_SENSORS
        ),
    )


class WGDashboardConfigurationSensor(WGDashboardConfigurationEntity, SensorEntity):
    """A sensor of a configuration."""

    entity_description: WGDashboardConfigurationSensorDescription

    def __init__(
        self,
        coordinator: WGDashboardCoordinator,
        configuration: str,
        description: WGDashboardConfigurationSensorDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, configuration, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float:
        """Return the state of the sensor."""
        return self.entity_description.value_fn(self.configuration)


class WGDashboardPeerSensor(WGDashboardPeerEntity, SensorEntity):
    """A sensor of a peer."""

    entity_description: WGDashboardPeerSensorDescription

    def __init__(
        self,
        coordinator: WGDashboardCoordinator,
        configuration: str,
        peer_id: str,
        description: WGDashboardPeerSensorDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, configuration, peer_id, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float:
        """Return the state of the sensor."""
        return self.entity_description.value_fn(self.peer)
