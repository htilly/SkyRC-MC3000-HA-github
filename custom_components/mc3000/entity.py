"""Base of the integration's entities."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .controller import Controller


class Mc3000Entity(Entity):
    """Entity that shows the controller's state."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, controller: Controller, platform: str, key: str) -> None:
        """Use fixed entity ids: the dashboard card looks them up."""
        self.controller = controller
        self.entity_id = f"{platform}.{DOMAIN}_{key}"
        self._attr_unique_id = f"{DOMAIN}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, "controller")},
            name="SkyRC MC3000",
            manufacturer="SkyRC",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """Follow the controller."""
        self.async_on_remove(
            self.controller.async_add_listener(self.async_write_ha_state)
        )
