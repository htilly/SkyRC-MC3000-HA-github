"""The sequence does the same as the YAML package it replaces.

Every scenario runs twice on the simulated charger: with the former package
(tests/legacy) and with the integration. Compared are every start and stop
sent to the charger with all values, the stages with their moments, attempts
and current factors, the measurements, the log and the final report.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import random
import re
import shutil
from unittest.mock import patch

import pytest
import yaml

from homeassistant.core import HomeAssistant, SupportsResponse
from homeassistant.helpers.template import async_load_custom_templates
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from .charger import Charger

LEGACY = Path(__file__).parent / "legacy"
TYPES = {
    "p28a": {
        "name": "Molicel P28A", "chem": "LiIon", "cap": 2800, "chg_std": 2800,
        "v_max": 4200, "v_cut": 2500, "v_store": 3600, "ir": 20,
    }
}  # fmt: skip
CELLS = {"c1": {"type": "p28a", "print": "#3"}}
ON_CHARGER = ("laden1", "laden2", "ontladen", "opslag", "cd")
MINUTES = {
    "rust1": 30, "rust2": 30, "rust3": 30, "ir": 3, "zo_wacht": 60, "zo_meet": 1440,
    "koelen": 15, "pauze": 15,
}  # fmt: skip
FAULTS = {
    "temp": "FAULT: battery temperature too high",
    "temp2": "FAULT: temperature too high",
    "time": "FAULT: time protection",
    "cap": "FAULT: capacity protection",
    "supply": "FAULT: input voltage too low",
    "adc": "FAULT: MCP3424-1 error",
    "short": "FAULT: battery short circuit",
    "break": "FAULT: connection break",
}
END = ("klaar", "afgebroken", "gestopt")


class Old:
    """The YAML package."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.reports: list[dict] = []
        self.truncated = False

    async def setup(self, self_discharge: bool) -> None:
        config = Path(self.hass.config.config_dir)
        (config / "custom_templates").mkdir(exist_ok=True)
        shutil.copy(LEGACY / "mc3000.jinja", config / "custom_templates")
        await async_load_custom_templates(self.hass)

        async def _report(call) -> dict:
            self.reports.append(dict(call.data))
            return {"success": True}

        self.hass.services.async_register(
            "mc3000", "create_report", _report,
            supports_response=SupportsResponse.OPTIONAL,
        )  # fmt: skip
        for name in ("notify", "sync_reports", "backup_cells"):
            self.hass.services.async_register("mc3000", name, lambda call: None)
        package = yaml.safe_load((LEGACY / "package.yaml").read_text())
        for domain in (
            "template", "input_boolean", "input_text", "input_datetime", "script", "automation",
        ):  # fmt: skip
            assert await async_setup_component(
                self.hass, domain, {domain: package[domain]}
            )
        await self.hass.async_block_till_done()
        self.hass.bus.async_fire("mc3000_db_set", {"types": TYPES, "cells": CELLS})
        await self.hass.async_block_till_done()
        await self._set("cel", "c1")
        await self.hass.services.async_call(
            "input_boolean", "turn_on" if self_discharge else "turn_off",
            {"entity_id": "input_boolean.mc3000_zelfontlading"}, blocking=True,
        )  # fmt: skip

    async def _set(self, name: str, value: str) -> None:
        await self.hass.services.async_call(
            "input_text", "set_value",
            {"entity_id": f"input_text.mc3000_ch1_{name}", "value": value}, blocking=True,
        )  # fmt: skip

    def _get(self, name: str) -> str:
        return self.hass.states.get(f"input_text.mc3000_ch1_{name}").state

    async def start(self, program: str) -> None:
        await self.hass.services.async_call(
            "script", "turn_on",
            {"entity_id": "script.mc3000_programma_start",
             "variables": {"channel": 1, "program": program}}, blocking=True,
        )  # fmt: skip

    async def stop(self) -> None:
        await self.hass.services.async_call(
            "script", "mc3000_programma_stop", {"channel": 1}, blocking=True
        )

    def progress(self) -> tuple:
        stage, attempt, _, resume, factor = (self._get("kt") + "||||").split("|")[:5]
        data = self._get("kt_data")
        if max(len(data), len(self._get("kt_log"))) >= 255:
            self.truncated = True  # an input_text holds no more
        return stage, int(attempt or 0), float(factor or 1), resume

    async def remove(self) -> None:
        for name in list(self.hass.services.async_services_for_domain("script")):
            if name.startswith("mc3000"):
                self.hass.services.async_remove("script", name)
        await self.hass.services.async_call(
            "automation", "turn_off", {"entity_id": "all"}, blocking=True
        )
        for name in list(self.hass.services.async_services_for_domain("mc3000")):
            self.hass.services.async_remove("mc3000", name)


class New:
    """The integration."""

    truncated = False

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.reports: list[dict] = []

    async def setup(self, self_discharge: bool) -> None:
        entry = MockConfigEntry(domain="mc3000")
        entry.add_to_hass(self.hass)
        assert await self.hass.config_entries.async_setup(entry.entry_id)
        await self.hass.async_block_till_done()
        self.controller = entry.runtime_data

        async def _report(hass: HomeAssistant, report: dict) -> str:
            self.reports.append(report)
            return "tag"

        patcher = patch(
            "custom_components.mc3000.controller.async_create_report", _report
        )
        patcher.start()
        self.hass.bus.async_listen_once("test_done", lambda _: patcher.stop())
        await self._call("save_cells", types=TYPES, cells=CELLS)
        await self._call("choose_cell", channel=1, cell="c1")
        await self.controller.async_set_self_discharge(self_discharge)

    async def _call(self, name: str, **data) -> None:
        await self.hass.services.async_call("mc3000", name, data, blocking=True)

    async def start(self, program: str) -> None:
        await self._call("start_program", channel=1, program=program)

    async def stop(self) -> None:
        await self._call("stop_program", channel=1)

    def progress(self) -> tuple:
        chan = self.controller.channels[1]
        return chan.stage, chan.attempt, float(chan.factor), chan.resume


def normal_report(report: dict) -> tuple:
    """Parts of a report both make, without the clock times of the log."""
    extra = re.sub(r" \d\d-\d\d \d\d:\d\d", "", report["extra"])
    parts = dict(p.split("=", 1) for p in extra.split(";") if "=" in p)
    return report["program"], report["outcome"], report["cell"], parts


async def run(
    hass: HomeAssistant,
    freezer,
    engine: Old | New,
    program: str,
    self_discharge: bool,
    event: Callable[[int, str], str],
) -> dict:
    """Run a program; event(n, stage) says what happens at each step."""
    hass.config.language = "nl"  # the package only has Dutch texts
    charger = Charger(hass, freezer)
    await engine.setup(self_discharge)
    charger.connect()
    began = dt_util.utcnow()
    stages: list[tuple] = []
    await engine.start(program)
    for n in range(60):
        await charger.settle()
        stage, *rest = engine.progress()
        minutes = round((dt_util.utcnow() - began).total_seconds() / 60)
        stages.append((stage, *rest, minutes, engine.truncated))
        if stage in END:
            break
        what = event(n, stage)
        if what == "user_stop":
            await engine.stop()
        elif stage in ON_CHARGER:
            if what == "no_start":
                # It started, so let it fail to start the next time instead
                charger.starts = False
                what = "done"
            await charger.tick(3600)
            if charger.status(1) not in ("Charging", "Discharging"):
                await charger.settle(200)
                continue
            # A measurable difference per step
            charger.set(1, voltage=f"{3.5 + 0.01 * n:.3f}", temperature="30")
            if what == "done":
                charger.set(1, status="Done")
            elif what in ("stop_cold", "stop_hot"):
                charger.set(1, temperature="46" if what == "stop_hot" else "42")
                charger.set(1, status="Standby")
                await charger.tick(30)
                await charger.tick(31)
            elif what == "stop_short":
                # Standby for less than a minute is not a stop
                charger.set(1, status="Standby")
                await charger.tick(40)
                charger.set(1, status="Charging")
                await charger.tick(40)
                charger.set(1, status="Done")
            else:
                if what.startswith("temp"):
                    charger.set(1, temperature="50")
                charger.set(1, status=FAULTS[what])
        elif what == "removed":
            charger.set(1, voltage="0.010")
            await charger.tick(100)
            await charger.tick(30)
        else:
            charger.set(1, voltage=f"{3.5 + 0.01 * n:.3f}")
            charger.set(1, temperature="33" if what == "hot" else "31")
            if stage == "ir" and what == "ir_old":
                charger.set(1, ir_test="unknown")
            await charger.tick(MINUTES[stage] * 60 - 30)
            await charger.tick(35)
    await charger.settle(10)
    await charger.tick(200)  # the package's last script waits 3 minutes
    await charger.settle(3)
    return {
        "stages": stages,
        "charger": charger.log,
        "reports": [normal_report(r) for r in engine.reports],
    }


async def compare(hass, freezer, tmp_path, program, self_discharge, event) -> dict:
    """Run both and compare."""
    hass.config.config_dir = str(tmp_path)
    old_engine = Old(hass)
    old = await run(hass, freezer, old_engine, program, self_discharge, event)
    await old_engine.remove()
    new = await run(hass, freezer, New(hass), program, self_discharge, event)
    hass.bus.async_fire("test_done")
    await hass.async_block_till_done()

    for left, right in zip(old["stages"], new["stages"], strict=False):
        if left[-1]:
            break  # the old package lost measurements from here on
        # The last field before "truncated" is the time in minutes
        ended = left[0] in END
        assert left[0] == right[0], (old["stages"], new["stages"])
        if not ended:
            assert left[1:3] == right[1:3], (left, right)
            if left[0] in ("koelen", "pauze"):
                assert left[3] == right[3]
        assert abs(left[4] - right[4]) <= 2, (left, right)
    else:
        assert len(old["stages"]) == len(new["stages"])
        assert old["charger"] == new["charger"]
        assert len(old["reports"]) == len(new["reports"])
        for left, right in zip(old["reports"], new["reports"], strict=True):
            assert left[:3] == right[:3]
            if not left[3]["log"].startswith(("laden1", "cd")):
                # The old log lost its beginning at 255 characters
                end = left[3].pop("log").split("|", 1)[1]
                assert right[3].pop("log").endswith(end)
            assert left[3] == right[3]
    assert new["stages"][-1][0] in END
    return new


def script(*events: str) -> Callable[[int, str], str]:
    """Events in order, then everything goes well."""
    return lambda n, stage: events[n] if n < len(events) else "done"


@pytest.mark.parametrize(
    ("program", "self_discharge", "steps"),
    [("kwaliteit", False, 8), ("kwaliteit", True, 10), ("capaciteit", True, 2)],
)
async def test_without_faults(hass, freezer, tmp_path, program, self_discharge, steps):
    """All stages, the measurements and the report."""
    new = await compare(hass, freezer, tmp_path, program, self_discharge, script())
    assert len(new["stages"]) == steps + 1
    assert new["reports"][0][1] == "Done"


STEPS = [
    ("kwaliteit", "laden1"), ("kwaliteit", "ontladen"), ("kwaliteit", "laden2"),
    ("kwaliteit", "opslag"), ("capaciteit", "cd"), ("capaciteit", "opslag"),
]  # fmt: skip


@pytest.mark.parametrize("times", [1, 2, 3])
@pytest.mark.parametrize("fault", [*FAULTS, "stop_cold", "stop_hot", "stop_short"])
@pytest.mark.parametrize(("program", "stage"), STEPS)
async def test_fault(hass, freezer, tmp_path, program, stage, fault, times):
    """Every fault in every charger step, one to three times in a row."""
    counts: dict[int, int] = {}

    def event(n: int, current: str) -> str:
        if n == 0:
            counts.clear()
        if current != stage or len(counts) >= times:
            return "done"
        counts[n] = 1
        return fault

    await compare(hass, freezer, tmp_path, program, True, event)


@pytest.mark.parametrize("stage", list(MINUTES))
async def test_cell_removed(hass, freezer, tmp_path, stage):
    """The cell is taken out while the test waits."""
    first = {"koelen": "temp", "pauze": "supply"}.get(stage, "done")

    def event(n: int, current: str) -> str:
        return "removed" if current == stage else first if n == 0 else "done"

    new = await compare(hass, freezer, tmp_path, "kwaliteit", True, event)
    assert new["reports"][0][1] == "FAULT: connection break"


@pytest.mark.parametrize(
    "events",
    [
        ("temp", "hot", "hot", "done"),  # not cool yet
        ("no_start",),  # the next step does not start
        ("user_stop",),
        ("done", "user_stop"),
        ("done",) * 6 + ("ir_old",),  # no IR measurement
        ("done",) * 7 + ("cap",),
    ],
)
async def test_special(hass, freezer, tmp_path, events):
    """Other courses."""
    await compare(hass, freezer, tmp_path, "kwaliteit", False, script(*events))


@pytest.mark.parametrize("seed", range(40))
async def test_random(hass, freezer, tmp_path, seed):
    """Random combinations of faults."""
    program = ("kwaliteit", "capaciteit")[seed % 4 == 3]
    weights = {"done": 12, "stop_hot": 1, "stop_cold": 0.2} | dict.fromkeys(FAULTS, 1)
    weights |= {"short": 0.2, "break": 0.2}

    def event(n: int, stage: str) -> str:
        rng = random.Random(f"{seed}-{n}")
        if stage in MINUTES:
            return rng.choices(("done", "hot", "removed"), (20, 5, 0.3))[0]
        return rng.choices(list(weights), list(weights.values()))[0]

    await compare(hass, freezer, tmp_path, program, seed % 2 == 0, event)
