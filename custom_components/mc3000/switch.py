"""Setting of the quality test."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import Mc3000ConfigEntry
from .entity import Mc3000Entity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: Mc3000ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the switch."""
    async_add_entities(
        [SelfDischargeSwitch(entry.runtime_data, "switch", "self_discharge")]
    )


class SelfDischargeSwitch(Mc3000Entity, SwitchEntity):
    """Include the 24 h self-discharge test in the quality test."""

    _attr_translation_key = "self_discharge"
    _attr_entity_category = EntityCategory.CONFIG

    @property
    def is_on(self) -> bool:
        """Whether it is included."""
        return self.controller.self_discharge

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Include it."""
        await self.controller.async_set_self_discharge(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Leave it out."""
        await self.controller.async_set_self_discharge(False)
