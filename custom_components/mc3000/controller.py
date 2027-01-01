"""Cell database, channel state and the test sequence.

Replaces the former YAML package. The ESP has one shared set of program
entities, so one channel at a time is programmed (see _apply). All state is
saved on every change, so a test survives a restart of Home Assistant.

The ESP's own temperature stop works independently of everything here.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from copy import deepcopy
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime, timedelta
import json
import logging
from pathlib import Path
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import (
    async_call_later,
    async_track_point_in_utc_time,
    async_track_state_change_event,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import report_texts, sequence as seq
from .const import CHANNELS, DOMAIN, ESP
from .messages import message
from .notifications import async_notify
from .params import Params, cell_params
from .reports import async_create_report, async_sync_github

_LOGGER = logging.getLogger(__name__)

ACTIVE = ("Charging", "Discharging", "Paused")
OFFLINE = ("unavailable", "unknown")
SINGLE = "enkel"  # stage of a program that is one charger run

STANDBY_TIMEOUT = 20
START_TIMEOUT = 90
START_ATTEMPTS = 2
CONFIRM_TIMEOUT = 5
STOPPED_HOLD = 60  # Standby this long = stopped
REMOVED_HOLD = 120  # below REMOVED_V this long = cell taken out
REMOVED_V = 0.5
RETRY_OFFLINE = 60
RECOVER_DELAY = 60
IR_MAX_AGE = 300
RESTART_GUARD = 120  # the ESP may retry a start this long after the button


@dataclass
class Channel(seq.TestState):
    """One slot of the charger. Saved as is, except the underscore fields."""

    cell: str = ""  # chosen in the dashboard
    test_cell: str = ""  # the cell the program was started with
    started: float = 0
    due: float = 0  # when the waiting time of the stage ends
    # Charger step: "" not started, "pressed" start sent, "running" seen active
    phase: str = ""

    _generation: int = 0  # changes with every stage: cancels older work
    _pressed: datetime | None = None
    _guard_until: datetime | None = None
    _timer: CALLBACK_TYPE | None = None
    _stop_hold: CALLBACK_TYPE | None = None
    _empty_hold: CALLBACK_TYPE | None = None

    @property
    def on_charger(self) -> bool:
        """Whether the current stage is a charger run."""
        return self.stage in seq.CHARGER_STAGES or self.stage == SINGLE

    @property
    def waiting(self) -> bool:
        """Whether the current stage waits for its timer."""
        return self.stage in seq.WAIT_MINUTES

    def as_dict(self) -> dict[str, Any]:
        """State to save."""
        return {name: deepcopy(getattr(self, name)) for name in SAVED}

    def cancel(self, *names: str) -> None:
        """Cancel timers."""
        for name in names:
            if (cancel := getattr(self, name)) is not None:
                cancel()
                setattr(self, name, None)


SAVED = tuple(f.name for f in fields(Channel) if not f.name.startswith("_"))


@dataclass
class Database:
    """Cell types and cells of the dashboard."""

    types: dict[str, dict[str, Any]] = field(default_factory=dict)
    cells: dict[str, dict[str, Any]] = field(default_factory=dict)


class Controller:
    """Runs the programs of all four channels."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Prepare; async_load and async_start do the rest."""
        self.hass = hass
        self.entry = entry
        self.db = Database()
        self.self_discharge = False
        self.channels = {ch: Channel() for ch in CHANNELS}
        self._store: Store[dict[str, Any]] = Store(hass, 1, DOMAIN)
        self._apply_lock = asyncio.Lock()
        self._listeners: list[Callable[[], None]] = []
        self._backup = Path(hass.config.path("mc3000_cellen.json"))

    # ------------------------------------------------------------- storage

    async def async_load(self) -> None:
        """Load the saved state, or the cells of the former YAML package."""
        saved = await self._store.async_load()
        if saved is None:
            try:
                await self._read_backup()
            except FileNotFoundError:
                pass
            except (OSError, ValueError, KeyError, TypeError) as err:
                _LOGGER.warning("Could not import %s: %s", self._backup, err)
            return
        self.db = Database(saved["types"], saved["cells"])
        self.self_discharge = saved["self_discharge"]
        for ch, data in saved["channels"].items():
            self.channels[int(ch)] = Channel(
                **{k: v for k, v in data.items() if k in SAVED}
            )

    async def _save(self) -> None:
        self.async_update_listeners()
        await self._store.async_save(
            {
                "types": self.db.types,
                "cells": self.db.cells,
                "self_discharge": self.self_discharge,
                "channels": {str(n): c.as_dict() for n, c in self.channels.items()},
            }
        )

    async def _read_backup(self) -> None:
        text = await self.hass.async_add_executor_job(self._backup.read_text, "utf-8")
        data = json.loads(text)
        self.db = Database(dict(data["types"]), dict(data.get("cells") or {}))

    async def async_save_cells(self, types: dict, cells: dict) -> None:
        """Replace the cell database and back it up."""
        self.db = Database(types, cells)
        await self._save()
        await self.async_backup()

    async def async_backup(self) -> None:
        """Write the cell database to a file the user can keep."""
        if not self.db.types:
            return  # never overwrite a good backup with an empty database
        text = json.dumps(
            {**asdict(self.db), "saved": dt_util.now().isoformat()},
            ensure_ascii=False,
            indent=1,
        )

        def _write() -> None:
            temp = self._backup.with_suffix(".tmp")
            temp.write_text(text, "utf-8")
            temp.replace(self._backup)

        await self.hass.async_add_executor_job(_write)

    async def async_restore(self) -> None:
        """Put the backup of the cell database back."""
        try:
            await self._read_backup()
        except (OSError, ValueError, KeyError, TypeError) as err:
            raise HomeAssistantError(f"{self._backup.name}: {err}") from err
        await self._save()

    async def async_set_self_discharge(self, on: bool) -> None:
        """Include the self-discharge test in the quality test."""
        self.self_discharge = on
        await self._save()

    # ----------------------------------------------------------- listeners

    @callback
    def async_add_listener(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Call update after every change."""
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    @callback
    def async_update_listeners(self) -> None:
        """Tell the entities about a change."""
        for update in self._listeners:
            update()

    def cell_type(self, cell_id: str) -> dict[str, Any] | None:
        """Type of a cell, None if it is not (or no longer) in the database."""
        cell = self.db.cells.get(cell_id)
        return self.db.types.get(cell.get("type")) if cell else None

    def _storage(self, chan: Channel) -> bool:
        """Whether a test of this cell ends at a storage voltage."""
        cell_type = self.cell_type(chan.test_cell) or {}
        return cell_type.get("chem") not in seq.NO_STORAGE

    def label(self, cell_id: str) -> str:
        """Name of a cell: type and print."""
        if (cell_type := self.cell_type(cell_id)) is None:
            return ""
        parts = (cell_type.get("name"), self.db.cells[cell_id].get("print"))
        return " · ".join(p for p in parts if p)[:60]

    # ------------------------------------------------------------ charger

    def _state(self, ch: int, name: str) -> str:
        state = self.hass.states.get(f"sensor.{ESP}_ch{ch}_{name}")
        return state.state if state else "unavailable"

    def _number(self, ch: int, name: str) -> float | None:
        try:
            value = float(self._state(ch, name))
        except ValueError:
            return None
        return value if value == value else None  # not NaN

    async def _call(self, domain: str, service: str, name: str, **data: Any) -> None:
        await self.hass.services.async_call(
            domain, service, {"entity_id": f"{domain}.{ESP}_{name}", **data}, True
        )

    async def _stop_channel(self, ch: int) -> None:
        await self._call("switch", "turn_off", f"ch{ch}_charging")

    async def _wait_for(
        self, entity_ids: list[str], ready: Callable[[], bool], timeout: float
    ) -> bool:
        """Wait until ready() is true after a change of one of the entities."""
        if ready():
            return True
        changed = asyncio.Event()
        unsub = async_track_state_change_event(
            self.hass, entity_ids, callback(lambda _: changed.set())
        )
        expired = asyncio.Event()

        @callback
        def _expire(_: datetime) -> None:
            expired.set()
            changed.set()

        cancel = async_call_later(self.hass, timeout, _expire)
        try:
            while not ready():
                if expired.is_set():
                    return False
                await changed.wait()
                if not expired.is_set():
                    changed.clear()
            return True
        finally:
            unsub()
            cancel()

    async def _apply(self, ch: int, mode: str, factor: float) -> str | None:
        """Send a program to one channel and start it. Returns an error text.

        Stops without starting when the stage changes meanwhile (the user
        pressed stop) or when the ESP does not confirm the values.
        """
        chan = self.channels[ch]
        generation = chan._generation
        async with self._apply_lock:
            if chan._generation != generation:
                return "cancelled"
            if (cell_type := self.cell_type(chan.test_cell)) is None:
                return "cell not in the database"
            if self._state(ch, "status") in OFFLINE:
                return "charger not connected"
            params = cell_params(cell_type, mode, factor)
            try:
                error = await self._program(ch, params)
                if error is None and chan._generation != generation:
                    error = "cancelled"
                if error is not None:
                    return error
                chan._pressed = dt_util.utcnow()
                chan.phase = "pressed"
                await self._call(
                    "button",
                    "press",
                    "program_ir_test_selected_channels"
                    if mode == "ir"
                    else "program_apply_to_selected_channels",
                )
            except HomeAssistantError as err:
                _LOGGER.warning("Ch%s: %s", ch, err)
                return str(err)
            if chan._generation == generation:
                if self._state(ch, "status") in ACTIVE:
                    chan.phase = "running"
                await self._save()
            # The ESP takes the values over at the press; then the next channel
            await asyncio.sleep(3)
        return None

    async def _program(self, ch: int, params: Params) -> str | None:
        """Set the shared program entities of the ESP for one channel."""
        status = f"sensor.{ESP}_ch{ch}_status"
        # After Done or a FAULT the charger ignores a start: Standby first
        if self._state(ch, "status") != "Standby":
            await self._stop_channel(ch)
            await self._wait_for(
                [status],
                lambda: self._state(ch, "status") == "Standby",
                STANDBY_TIMEOUT,
            )
            await asyncio.sleep(2)

        battery = f"select.{ESP}_program_battery_type"
        current = self.hass.states.get(battery)
        if current is None or current.state != params.battery_type:
            await self._call(
                "select", "select_option", "program_battery_type",
                option=params.battery_type,
            )  # fmt: skip
            # The ESP then first sets its own default voltages for the type
            await asyncio.sleep(2)

        numbers = {
            "capacity": params.capacity_limit,
            "charge_current": params.charge_current,
            "discharge_current": params.discharge_current,
            "charge_cutoff_voltage": params.charge_cutoff,
            "discharge_cutoff_voltage": params.discharge_cutoff,
            "charge_end_current": params.charge_end_current,
            "discharge_end_current": params.discharge_current,
            "time_cutoff": params.time_cutoff,
            "temperature_cutoff": params.temperature_cutoff,
            "cycle_count": 1,
        }
        if 2000 <= params.storage_voltage <= 4000:
            numbers["storage_voltage"] = params.storage_voltage
        for name, value in numbers.items():
            await self._call("number", "set_value", f"program_{name}", value=value)
        selects = {"mode": params.mode, "cycle_mode": params.cycle_mode}
        for name, option in selects.items():
            await self._call(
                "select", "select_option", f"program_{name}", option=option
            )
        for other in CHANNELS:
            await self._call(
                "switch",
                "turn_on" if other == ch else "turn_off",
                f"program_apply_to_channel_{other}",
            )
        await asyncio.sleep(1)

        # Calls to an unavailable entity are skipped silently: never start
        # before the ESP reports back exactly these values.
        expected: dict[str, str | int] = {battery: params.battery_type}
        expected |= {f"number.{ESP}_program_{k}": v for k, v in numbers.items()}
        expected |= {f"select.{ESP}_program_{k}": v for k, v in selects.items()}
        expected |= {
            f"switch.{ESP}_program_apply_to_channel_{n}": "on" if n == ch else "off"
            for n in CHANNELS
        }

        def _wrong() -> list[str]:
            return [
                entity_id
                for entity_id, value in expected.items()
                if (state := self.hass.states.get(entity_id)) is None
                or not _same(state.state, value)
            ]

        if not await self._wait_for(
            list(expected), lambda: not _wrong(), CONFIRM_TIMEOUT
        ):
            return f"value not confirmed: {', '.join(_wrong())}"
        return None

    # ------------------------------------------------------------- actions

    async def async_choose_cell(self, ch: int, cell: str) -> None:
        """Put a cell on a channel ("" = none)."""
        if cell and self.cell_type(cell) is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="unknown_cell"
            )
        self.channels[ch].cell = cell
        await self._save()

    async def async_start_program(self, ch: int, program: str) -> None:
        """Start a program on a channel with the values of its cell."""
        chan = self.channels[ch]
        error = None
        if self.legacy_package():
            error = "legacy_package"
        elif self.cell_type(chan.cell) is None:
            error = "no_cell"
        elif self._state(ch, "status") in OFFLINE:
            error = "not_connected"
        if error:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key=error,
                translation_placeholders={"channel": str(ch)},
            )
        chan.program = program
        chan.test_cell = chan.cell
        chan.started = int(dt_util.utcnow().timestamp())
        chan.data, chan.notes, chan.log = {}, [], []
        chan.resume = ""
        chan._guard_until = None
        stage = seq.FIRST_STAGE.get(program, "" if program == "ir" else SINGLE)
        await self._go(ch, seq.Step(stage, attempt=0, factor=1))
        if program == "ir":
            self._task(self._single_ir(ch), ch)

    async def async_stop_program(self, ch: int) -> None:
        """Stop the channel and abort a running test."""
        chan = self.channels[ch]
        now = dt_util.utcnow()
        if chan._pressed and now - chan._pressed < timedelta(seconds=RESTART_GUARD):
            # The ESP may still be checking, and repeating, the start
            chan._guard_until = now + timedelta(seconds=RESTART_GUARD)
        test = chan.program in seq.TEST_PROGRAMS
        self._set_stage(chan, "gestopt" if test else "")
        try:
            await self._stop_channel(ch)
        finally:
            await self._save()

    def legacy_package(self) -> bool:
        """Whether the former YAML package is still loaded.

        Two sequences must never drive the same charger.
        """
        return self.hass.services.has_service("script", "mc3000_kt_fase")

    # -------------------------------------------------------------- stages

    def _task(self, coro: Any, ch: int) -> None:
        self.entry.async_create_background_task(self.hass, coro, f"{DOMAIN} ch{ch}")

    @staticmethod
    def _set_stage(chan: Channel, stage: str) -> None:
        chan.stage = stage
        chan.phase = ""
        chan.due = 0
        chan._generation += 1
        chan.cancel("_timer", "_stop_hold")

    async def _go(self, ch: int, decision: seq.Step | seq.Finish) -> None:
        """Carry out a decision of the sequence."""
        if isinstance(decision, seq.Finish):
            await self._finish(ch, decision)
            return
        chan = self.channels[ch]
        self._set_stage(chan, decision.stage)
        if decision.attempt is not None:
            chan.attempt = decision.attempt
        if decision.resume is not None:
            chan.resume = decision.resume
        if decision.factor is not None:
            chan.factor = decision.factor
        if chan.stage and chan.stage != SINGLE:
            chan.log.append(f"{chan.stage} {dt_util.now():%d-%m %H:%M}")
        if minutes := seq.WAIT_MINUTES.get(chan.stage):
            self._schedule(ch, minutes * 60)
        await self._save()
        if chan.on_charger:
            self._task(self._run_step(ch), ch)
        elif chan.stage == "ir":
            self._task(self._apply(ch, "ir", chan.factor), ch)

    async def _run_step(self, ch: int) -> None:
        """Start a charger step and check that it really runs."""
        chan = self.channels[ch]
        generation = chan._generation
        mode = chan.program if chan.stage == SINGLE else chan.stage
        name = mode
        if chan.stage in ("laden1", "laden2"):
            mode = "laden"
        error: str | None = None
        for _ in range(START_ATTEMPTS):
            chan.phase = ""
            error = await self._apply(ch, mode, chan.factor)
            if chan._generation != generation:
                return
            if error is None and await self._wait_for(
                [f"sensor.{ESP}_ch{ch}_status"],
                lambda: chan._generation != generation or chan.phase == "running",
                START_TIMEOUT,
            ):
                return
        if chan._generation != generation:
            return
        result = self.hass.states.get(f"sensor.{ESP}_program_apply_result")
        reason = error or (result.state if result else "unknown")
        language = self.hass.config.language
        await self._go(
            ch,
            seq.Finish(
                report_texts.text(
                    language,
                    "not_started",
                    stage=report_texts.stage_name(language, name),
                    reason=reason,
                ),
                aborted=True,
            ),
        )

    async def _single_ir(self, ch: int) -> None:
        """The quick IR test on its own: the ESP does everything."""
        if (error := await self._apply(ch, "ir", 1)) not in (None, "cancelled"):
            await self._notify(ch, "not_started", reason=error)

    def _schedule(self, ch: int, seconds: float) -> None:
        chan = self.channels[ch]
        chan.cancel("_timer")
        due = dt_util.utcnow() + timedelta(seconds=seconds)
        chan.due = due.timestamp()

        @callback
        def _due(_: datetime) -> None:
            chan._timer = None
            self._task(self._on_timer(ch, chan._generation), ch)

        chan._timer = async_track_point_in_utc_time(self.hass, _due, due)

    async def _on_timer(self, ch: int, generation: int) -> None:
        chan = self.channels[ch]
        if chan._generation != generation or not chan.waiting:
            return
        volts = self._number(ch, "voltage")
        temp = self._number(ch, "temperature")
        if self._state(ch, "status") in OFFLINE or volts is None or temp is None:
            # Never decide (or charge a hot cell) on missing measurements
            self._schedule(ch, RETRY_OFFLINE)
            await self._save()
            return
        await self._go(
            ch,
            seq.on_timer(
                chan,
                _mv(volts),
                temp,
                self._fresh_ir(ch),
                self.self_discharge,
                self._storage(chan),
            ),
        )

    def _fresh_ir(self, ch: int) -> int | None:
        state = self.hass.states.get(f"sensor.{ESP}_ch{ch}_ir_test")
        value = self._number(ch, "ir_test")
        if state is None or value is None or value <= 0:
            return None
        age = (dt_util.utcnow() - state.last_reported).total_seconds()
        return round(value) if age < IR_MAX_AGE else None

    async def _finish(self, ch: int, finish: seq.Finish) -> None:
        """End of a program: report and notification."""
        chan = self.channels[ch]
        test = chan.program in seq.TEST_PROGRAMS
        started = test or chan.phase == "decided"
        end = dt_util.utcnow()
        language = self.hass.config.language
        measured = [f"{k}={v}" for k, v in chan.data.items()]
        if chan.notes:
            notes = [report_texts.note_text(language, note) for note in chan.notes]
            measured.append("notes=" + "|".join(notes))
        if chan.log:
            measured.append("log=" + "|".join(chan.log))
        report = {
            "channel": ch,
            "start": dt_util.as_local(dt_util.utc_from_timestamp(chan.started)),
            "end": dt_util.as_local(end + timedelta(seconds=1)),
            "program": report_texts.program_name(language, chan.program),
            "outcome": finish.outcome,
            "cell": chan.test_cell,
            "extra": ";".join(measured),
        }
        if test:
            self._set_stage(chan, "afgebroken" if finish.aborted else "klaar")
        else:
            self._set_stage(chan, "")
        await self._save()
        if started:
            self._task(self._report(ch, report, finish), ch)
        else:
            await self._notify(ch, "not_started", reason=finish.outcome)

    async def _report(
        self, ch: int, report: dict[str, Any], finish: seq.Finish
    ) -> None:
        await asyncio.sleep(5)  # the recorder writes with a short delay
        names = {"program": report["program"], "outcome": finish.outcome}
        try:
            await async_create_report(self.hass, report)
        except HomeAssistantError as err:
            await self._notify(ch, "report_failed", reason=str(err), **names)
            return
        await self._notify(ch, "aborted" if finish.aborted else "done", **names)
        await async_sync_github(self.hass)

    async def _notify(self, ch: int, key: str, **values: str) -> None:
        title, text = message(self.hass.config.language, key, channel=ch, **values)
        await async_notify(self.hass, title, text)

    # -------------------------------------------------------------- events

    async def async_start(self) -> None:
        """Follow the charger and pick up tests that were running."""
        status = {f"sensor.{ESP}_ch{ch}_status": ch for ch in CHANNELS}
        voltage = {f"sensor.{ESP}_ch{ch}_voltage": ch for ch in CHANNELS}

        @callback
        def _status(event: Event[EventStateChangedData]) -> None:
            old, new = event.data["old_state"], event.data["new_state"]
            if new is not None and (old is None or old.state != new.state):
                self._on_status(status[event.data["entity_id"]], new.state)

        @callback
        def _voltage(event: Event[EventStateChangedData]) -> None:
            self._on_voltage(voltage[event.data["entity_id"]])

        for entity_ids, listener in ((status, _status), (voltage, _voltage)):
            self.entry.async_on_unload(
                async_track_state_change_event(self.hass, list(entity_ids), listener)
            )
        for ch, chan in self.channels.items():
            if chan.waiting:
                left = chan.due - dt_util.utcnow().timestamp()
                self._schedule(ch, max(left, RECOVER_DELAY))
            elif chan.on_charger:
                self._task(self._recover(ch), ch)

        @callback
        def _check_legacy(_: HomeAssistant) -> None:
            if self.legacy_package():
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    "legacy_package",
                    is_fixable=False,
                    severity=ir.IssueSeverity.ERROR,
                    translation_key="legacy_package",
                )
            else:
                ir.async_delete_issue(self.hass, DOMAIN, "legacy_package")

        self.entry.async_on_unload(async_at_started(self.hass, _check_legacy))

    @callback
    def async_shutdown(self) -> None:
        """Stop following; the state is saved already."""
        for chan in self.channels.values():
            chan._generation += 1
            chan.cancel("_timer", "_stop_hold", "_empty_hold")

    async def _recover(self, ch: int) -> None:
        """Continue a charger step after a restart of Home Assistant."""
        chan = self.channels[ch]
        generation = chan._generation
        entity_id = f"sensor.{ESP}_ch{ch}_status"
        while self._state(ch, "status") in OFFLINE:
            await self._wait_for(
                [entity_id], lambda: self._state(ch, "status") not in OFFLINE, 3600
            )
        if chan._generation != generation:
            return
        if chan.phase == "":
            # Interrupted before the start was sent: do the step again
            await asyncio.sleep(RECOVER_DELAY)
            if chan._generation == generation:
                await self._run_step(ch)
            return
        await asyncio.sleep(10)  # let the other values of the ESP come in
        if chan._generation != generation:
            return
        # Started; what happened meanwhile counts as happening now
        chan.phase = "running"
        self._on_status(ch, self._state(ch, "status"))

    @callback
    def _on_status(self, ch: int, status: str) -> None:
        """Status of a channel changed."""
        chan = self.channels[ch]
        chan.cancel("_stop_hold")
        if status in OFFLINE:
            return  # the step goes on; decide when the ESP is back
        if (
            status in ACTIVE
            and chan._guard_until is not None
            and dt_util.utcnow() < chan._guard_until
        ):
            _LOGGER.warning("Ch%s started again after stop, stopping it", ch)
            self._task(self._stop_channel(ch), ch)
            return
        if not chan.on_charger:
            return
        if status in ACTIVE:
            if chan.phase == "pressed":
                chan.phase = "running"
                self._task(self._save(), ch)
            return
        if chan.phase != "running":
            return
        if status == "Standby":
            generation = chan._generation

            @callback
            def _stopped(_: datetime) -> None:
                chan._stop_hold = None
                if chan._generation == generation:
                    self._decide_stopped(ch)

            chan._stop_hold = async_call_later(self.hass, STOPPED_HOLD, _stopped)
            return
        if chan.stage == SINGLE:
            decision: seq.Step | seq.Finish = (
                seq.Finish()
                if status == "Done"
                else seq.Finish(status, aborted=True)
            )
        elif status == "Done":
            volts = self._number(ch, "voltage")
            decision = seq.on_done(
                chan,
                None if volts is None else _mv(volts),
                self.self_discharge,
                self._storage(chan),
            )
        else:
            decision = seq.on_fault(
                chan, status, self.self_discharge, self._storage(chan)
            )
        self._commit(ch, decision)

    @callback
    def _commit(self, ch: int, decision: seq.Step | seq.Finish) -> None:
        """Carry out a decision from a callback, blocking further events first."""
        chan = self.channels[ch]
        chan.phase = "decided"
        generation = chan._generation

        async def _carry_out() -> None:
            # The user may have pressed stop in the meantime
            if chan._generation == generation:
                await self._go(ch, decision)

        self._task(_carry_out(), ch)

    @callback
    def _decide_stopped(self, ch: int) -> None:
        chan = self.channels[ch]
        if chan.stage == SINGLE:
            self._set_stage(chan, "")
            self._task(self._save(), ch)
            return
        temp = self._number(ch, "temperature") or 0
        self._commit(ch, seq.on_stopped(chan, temp))

    @callback
    def _on_voltage(self, ch: int) -> None:
        """Notice a cell that is taken out while the test waits."""
        chan = self.channels[ch]
        volts = self._number(ch, "voltage")
        if volts is None or volts >= REMOVED_V:
            chan.cancel("_empty_hold")
            return
        if chan._empty_hold is not None:
            return

        @callback
        def _removed(_: datetime) -> None:
            chan._empty_hold = None
            if chan.waiting:
                self._commit(ch, seq.Finish("FAULT: connection break", aborted=True))

        chan._empty_hold = async_call_later(self.hass, REMOVED_HOLD, _removed)


def _mv(volts: float) -> int:
    return round(volts * 1000)


def _same(state: str, value: str | int) -> bool:
    """Whether an entity reports the value that was set."""
    if isinstance(value, str):
        return state == value
    try:
        return abs(float(state) - value) < 1
    except ValueError:
        return False
