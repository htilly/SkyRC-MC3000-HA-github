"""A simulated charger: the ESPHome entities the sequence works with."""

from __future__ import annotations

import asyncio
import time
from typing import Any

from homeassistant.core import HomeAssistant, ServiceCall, callback
from pytest_homeassistant.common import async_fire_time_changed

PRE = "skyrc_mc3000"
ACTIVE = ("Charging", "Discharging", "Paused")
NUMBERS = (
    "capacity", "charge_current", "discharge_current", "charge_cutoff_voltage",
    "discharge_cutoff_voltage", "charge_end_current", "discharge_end_current",
    "time_cutoff", "temperature_cutoff", "storage_voltage", "cycle_count",
)  # fmt: skip


class Charger:
    """Accepts the service calls and records every start and stop."""

    def __init__(self, hass: HomeAssistant, freezer: Any) -> None:
        """Create the entities and services."""
        self.hass = hass
        self.freezer = freezer
        self.log: list[tuple] = []
        self.starts = True  # whether a start works
        self.frozen: set[str] = set()  # entities that ignore new values
        for ch in range(1, 5):
            self.set(ch, status="Standby", voltage="3.600", temperature="25")
            self.set(ch, ir_test="unknown")
            hass.states.async_set(
                f"switch.{PRE}_program_apply_to_channel_{ch}", "on" if ch > 1 else "off"
            )
        for name in NUMBERS:
            hass.states.async_set(f"number.{PRE}_program_{name}", "1")
        hass.states.async_set(f"select.{PRE}_program_battery_type", "NiMH")
        hass.states.async_set(f"select.{PRE}_program_mode", "Charge")
        hass.states.async_set(f"select.{PRE}_program_cycle_mode", "C>D>C")
        hass.states.async_set(f"sensor.{PRE}_program_apply_result", "Ch1: geen reactie")
        self.connect()

    def connect(self) -> None:
        """Register the services, over those of Home Assistant's own switch."""
        for domain, service, handler in (
            ("number", "set_value", self._number),
            ("select", "select_option", self._select),
            ("switch", "turn_on", self._switch),
            ("switch", "turn_off", self._switch),
            ("button", "press", self._button),
        ):
            self.hass.services.async_register(domain, service, handler)

    def set(self, ch: int, **values: str) -> None:
        """Set sensors of a channel."""
        for name, value in values.items():
            self.hass.states.async_set(
                f"sensor.{PRE}_ch{ch}_{name}", value, force_update=name == "ir_test"
            )

    def status(self, ch: int) -> str:
        """Status of a channel."""
        return self.hass.states.get(f"sensor.{PRE}_ch{ch}_status").state

    def presses(self) -> list[dict]:
        """Values of every start."""
        return [entry[1] for entry in self.log if entry[0] == "start"]

    def _store(self, call: ServiceCall, value: Any) -> None:
        ids = call.data["entity_id"]
        for entity_id in [ids] if isinstance(ids, str) else ids:
            if entity_id not in self.frozen:
                self.hass.states.async_set(entity_id, str(value))

    @callback
    def _number(self, call: ServiceCall) -> None:
        self._store(call, float(call.data["value"]))

    @callback
    def _select(self, call: ServiceCall) -> None:
        self._store(call, call.data["option"])
        if "battery_type" in str(call.data["entity_id"]):
            for name in ("charge_cutoff_voltage", "discharge_cutoff_voltage"):
                self.hass.states.async_set(f"number.{PRE}_program_{name}", "1111")

    @callback
    def _switch(self, call: ServiceCall) -> None:
        ids = call.data["entity_id"]
        for entity_id in [ids] if isinstance(ids, str) else ids:
            if entity_id.endswith("_charging"):
                assert call.service == "turn_off"
                ch = int(entity_id.split("_ch")[1][0])
                self.log.append(("stop", ch))
                self.set(ch, status="Standby")
            else:
                self.hass.states.async_set(entity_id, call.service.split("_")[1])

    @callback
    def _button(self, call: ServiceCall) -> None:
        ids = call.data["entity_id"]
        entity_id = ids if isinstance(ids, str) else ids[0]
        state = self.hass.states.get
        values = {n: float(state(f"number.{PRE}_program_{n}").state) for n in NUMBERS}
        for name in ("battery_type", "mode", "cycle_mode"):
            values[name] = state(f"select.{PRE}_program_{name}").state
        values["channels"] = [
            ch for ch in range(1, 5)
            if state(f"switch.{PRE}_program_apply_to_channel_{ch}").state == "on"
        ]  # fmt: skip
        ir = "ir_test" in entity_id
        values["ir"] = ir
        self.log.append(("start", values))
        for ch in values["channels"]:
            if ir:
                self.set(ch, ir_test="21.4")
            elif self.starts:
                self.set(ch, status="Charging")

    async def tick(self, seconds: float) -> None:
        """Let time pass at once."""
        self.freezer.tick(seconds)
        async_fire_time_changed(self.hass)
        # Not async_block_till_done: that waits for the delays in scripts
        for _ in range(3):
            for _ in range(8):
                await asyncio.sleep(0)
            # Real time for file access in other threads; asyncio's is frozen
            await self.hass.loop.run_in_executor(None, time.sleep, 0.0005)

    async def settle(self, seconds: int = 14) -> None:
        """Let time pass second by second."""
        for _ in range(seconds):
            await self.tick(1)
