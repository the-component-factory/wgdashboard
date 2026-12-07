"""Switch platform for the WGDashboard integration."""

from collections.abc import Awaitable, Callable
from typing import Any

from aiowgdashboard import WGDashboardError
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import WGDashboardConfigEntry, WGDashboardCoordinator
from .entity import (
    WGDashboardConfigurationEntity,
    WGDashboardPeerEntity,
    async_add_dynamic_entities,
)

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WGDashboardConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the WGDashboard switches."""
    coordinator = entry.runtime_data
    async_add_dynamic_entities(
        entry,
        async_add_entities,
        lambda name: (WGDashboardConfigurationSwitch(coordinator, name),),
        lambda name, peer_id: (
            WGDashboardPeerAccessSwitch(coordinator, name, peer_id),
        ),
    )


class WGDashboardConfigurationSwitch(WGDashboardConfigurationEntity, SwitchEntity):
    """Brings the interface of a configuration up or down."""

    _attr_name = None
    _attr_translation_key = "configuration"

    def __init__(self, coordinator: WGDashboardCoordinator, configuration: str) -> None:
        """Initialize the switch."""
        super().__init__(coordinator, configuration, "status")

    @property
    def is_on(self) -> bool:
        """Return if the interface is up."""
        return self.configuration.status

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Bring the interface up."""
        await self._async_set_status(status=True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Bring the interface down."""
        await self._async_set_status(status=False)

    async def _async_set_status(self, *, status: bool) -> None:
        # WGDashboard can only toggle the interface.
        if self.configuration.status != status:
            try:
                await self.coordinator.client.toggle_configuration(
                    self.configuration_name
                )
            except WGDashboardError as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="command_failed",
                ) from err
        await self.coordinator.async_request_refresh()


class WGDashboardPeerAccessSwitch(WGDashboardPeerEntity, SwitchEntity):
    """Allows a peer. Turn it off to restrict the peer."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_translation_key = "access"

    def __init__(
        self, coordinator: WGDashboardCoordinator, configuration: str, peer_id: str
    ) -> None:
        """Initialize the switch."""
        super().__init__(coordinator, configuration, peer_id, "access")

    @property
    def is_on(self) -> bool:
        """Return if the peer has access."""
        data = self.coordinator.data[self.configuration_name]
        return self.peer_id not in data.restricted

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Allow the peer."""
        client = self.coordinator.client
        await self._async_call(client.allow_access_peers)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Restrict the peer."""
        client = self.coordinator.client
        await self._async_call(client.restrict_peers)

    async def _async_call(
        self, method: Callable[[str, list[str]], Awaitable[None]]
    ) -> None:
        try:
            await method(self.configuration_name, [self.peer_id])
        except WGDashboardError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
            ) from err
        await self.coordinator.async_request_refresh()
