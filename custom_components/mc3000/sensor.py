"""Cell database and the test progress per channel, read by the card."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import Mc3000ConfigEntry
from .const import CHANNELS
from .controller import SINGLE, Controller
from .entity import Mc3000Entity
from .sequence import CHARGER_STAGES, WAIT_MINUTES

IDLE = "idle"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: Mc3000ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors."""
    controller = entry.runtime_data
    async_add_entities(
        [CellsSensor(controller), *(TestSensor(controller, ch) for ch in CHANNELS)]
    )


class CellsSensor(Mc3000Entity, SensorEntity):
    """Number of cells; the database is in the attributes."""

    _attr_translation_key = "cells"
    _unrecorded_attributes = frozenset({"types", "cells"})

    def __init__(self, controller: Controller) -> None:
        """Set the id."""
        super().__init__(controller, "sensor", "cells")

    @property
    def native_value(self) -> int:
        """Number of cells."""
        return len(self.controller.db.cells)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The database."""
        return {"types": self.controller.db.types, "cells": self.controller.db.cells}


class TestSensor(Mc3000Entity, SensorEntity):
    """Stage of the program on one channel."""

    __test__ = False

    _attr_translation_key = "test"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [
        IDLE, SINGLE, *sorted(CHARGER_STAGES), *WAIT_MINUTES,
        "klaar", "afgebroken", "gestopt",
    ]  # fmt: skip
    _unrecorded_attributes = frozenset({"log", "data", "notes"})

    def __init__(self, controller: Controller, ch: int) -> None:
        """Set the id."""
        super().__init__(controller, "sensor", f"ch{ch}_test")
        self._attr_translation_placeholders = {"channel": str(ch)}
        self._ch = ch

    @property
    def native_value(self) -> str:
        """Current stage."""
        return self.controller.channels[self._ch].stage or IDLE

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Everything the card shows about the program."""
        chan = self.controller.channels[self._ch]
        return {
            "cell": chan.cell,
            "label": self.controller.label(chan.cell),
            "program": chan.program,
            "attempt": chan.attempt,
            "resume": chan.resume,
            "started": chan.started or None,
            "next_step": dt_util.utc_from_timestamp(chan.due).isoformat()
            if chan.due
            else None,
            "data": dict(chan.data),
            "notes": list(chan.notes),
            "log": list(chan.log),
        }
