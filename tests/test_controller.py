"""What the integration does beyond the former package: safety and recovery."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from custom_components.mc3000 import sequence as seq
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry, async_mock_service

from .charger import Charger

TYPES = {
    "p28a": {"name": "Molicel P28A", "chem": "LiIon", "cap": 2800, "v_store": 3600},
    "aa": {"name": "AA", "chem": "NiMH", "cap": 2000},
}
CELLS = {"c1": {"type": "p28a", "print": "#3"}, "c2": {"type": "aa"}}


class Setup:
    """Integration, charger and the reports that were made."""

    def __init__(self, hass, charger, entry) -> None:
        self.hass = hass
        self.charger = charger
        self.entry = entry
        self.reports: list[dict] = []
        self.notes: list[tuple] = []

    async def call(self, name: str, **data) -> None:
        """Call an action."""
        await self.hass.services.async_call("mc3000", name, data, blocking=True)

    def stage(self, ch: int = 1) -> str:
        """Stage as the card sees it."""
        return self.hass.states.get(f"sensor.mc3000_ch{ch}_test").state

    async def restart(self, while_down=lambda: None) -> None:
        """Stop and start the integration, as a restart does."""
        assert await self.hass.config_entries.async_unload(self.entry.entry_id)
        while_down()
        assert await self.hass.config_entries.async_setup(self.entry.entry_id)
        self.charger.connect()


@pytest.fixture
async def mc(hass, freezer, tmp_path):
    """Everything ready, a cell on channels 1 and 2."""
    hass.config.config_dir = str(tmp_path)
    entry = MockConfigEntry(domain="mc3000")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    setup = Setup(hass, Charger(hass, freezer), entry)

    async def report(_, data) -> str:
        setup.reports.append(data)
        return "tag"

    async def notify(_, title, text) -> None:
        setup.notes.append((title, text))

    module = "custom_components.mc3000.controller"
    with (
        patch(f"{module}.async_create_report", report),
        patch(f"{module}.async_notify", notify),
    ):
        await setup.call("save_cells", types=TYPES, cells=CELLS)
        await setup.call("choose_cell", channel=1, cell="c1")
        await setup.call("choose_cell", channel=2, cell="c2")
        yield setup


async def test_restart_during_charge(mc) -> None:
    """A step that ended while Home Assistant was down is picked up."""
    await mc.call("start_program", channel=1, program="kwaliteit")
    await mc.charger.settle()
    await mc.restart()
    await mc.charger.settle()
    assert mc.stage() == "laden1"
    assert len(mc.charger.presses()) == 1  # not started again
    await mc.restart(lambda: mc.charger.set(1, status="Done", voltage="4.190"))
    await mc.charger.settle()
    assert mc.stage() == "rust1"
    state = mc.hass.states.get("sensor.mc3000_ch1_test")
    assert state.attributes["data"] == {"v_vol": 4190}
    assert state.attributes["cell"] == "c1"


async def test_restart_before_charger_connects(mc) -> None:
    """Nothing is decided until the ESP is back."""
    await mc.call("start_program", channel=1, program="kwaliteit")
    await mc.charger.settle()
    await mc.restart(lambda: mc.charger.set(1, status="unavailable"))
    await mc.charger.tick(600)
    assert mc.stage() == "laden1"
    mc.charger.set(1, status="FAULT: battery temperature too high")
    await mc.charger.settle()
    assert mc.stage() == "koelen"


async def test_restart_before_start_was_sent(mc) -> None:
    """The step is then started after all."""
    await mc.call("start_program", channel=1, program="capaciteit")
    await mc.restart()
    await mc.charger.settle()
    assert mc.charger.presses() == []
    await mc.charger.tick(60)
    await mc.charger.settle()
    assert len(mc.charger.presses()) == 1
    assert mc.charger.status(1) == "Charging"


async def test_restart_during_rest(mc) -> None:
    """A waiting time keeps running, one that passed ends after a minute."""
    await mc.call("start_program", channel=1, program="kwaliteit")
    await mc.charger.settle()
    mc.charger.set(1, status="Done")
    await mc.charger.settle(3)
    assert mc.stage() == "rust1"
    await mc.charger.tick(600)
    await mc.restart()
    await mc.charger.tick(900)
    assert mc.stage() == "rust1"
    await mc.restart(lambda: mc.charger.freezer.tick(3600))
    await mc.charger.tick(50)
    assert mc.stage() == "rust1"
    await mc.charger.tick(15)
    await mc.charger.settle(1)
    assert mc.stage() == "ontladen"


async def test_connection_lost(mc) -> None:
    """A step that ends during a connection loss is not missed."""
    await mc.call("start_program", channel=1, program="kwaliteit")
    await mc.charger.settle()
    mc.charger.set(1, status="unavailable")
    await mc.charger.tick(900)
    mc.charger.set(1, status="Done")
    await mc.charger.settle(3)
    assert mc.stage() == "rust1"


async def test_no_decision_without_measurements(mc) -> None:
    """A hot cell is not charged because its temperature is unknown."""
    await mc.call("start_program", channel=1, program="kwaliteit")
    await mc.charger.settle()
    mc.charger.set(1, status="FAULT: temperature too high")
    await mc.charger.settle(2)
    mc.charger.set(1, temperature="unavailable", voltage="unavailable")
    await mc.charger.tick(920)
    await mc.charger.settle()
    assert mc.stage() == "koelen"
    assert len(mc.charger.presses()) == 1
    mc.charger.set(1, temperature="28", voltage="3.9")
    await mc.charger.tick(61)
    await mc.charger.settle()
    assert mc.stage() == "laden1"
    assert mc.charger.presses()[1]["charge_current"] == 1050


@pytest.mark.parametrize("seconds", range(8))
async def test_stop_while_starting(mc, seconds) -> None:
    """After stop nothing runs, whenever it is pressed."""
    await mc.call("start_program", channel=1, program="kwaliteit")
    await mc.charger.settle(seconds)
    await mc.call("stop_program", channel=1)
    sent = len(mc.charger.presses())
    await mc.charger.settle(20)
    await mc.charger.tick(100)
    await mc.charger.settle()
    assert len(mc.charger.presses()) == sent
    assert mc.charger.status(1) == "Standby"
    assert mc.stage() == "gestopt"
    assert mc.reports == []


async def test_esp_repeats_start_after_stop(mc) -> None:
    """A late start of the ESP is stopped again, a start by hand is not."""
    await mc.call("start_program", channel=1, program="laden")
    await mc.charger.settle(8)
    await mc.call("stop_program", channel=1)
    await mc.charger.settle(5)
    mc.charger.set(1, status="Charging")
    await mc.charger.settle(2)
    assert mc.charger.status(1) == "Standby"
    await mc.charger.tick(300)
    mc.charger.set(1, status="Charging")
    await mc.charger.settle(2)
    assert mc.charger.status(1) == "Charging"


@pytest.mark.parametrize(
    "entity_id",
    [
        "number.skyrc_mc3000_program_charge_cutoff_voltage",
        "number.skyrc_mc3000_program_charge_current",
        "select.skyrc_mc3000_program_battery_type",
        "select.skyrc_mc3000_program_mode",
    ],
)
async def test_value_not_taken_over(mc, entity_id) -> None:
    """Never start when the ESP reports another value than the cell needs."""
    mc.hass.states.async_set("select.skyrc_mc3000_program_mode", "Refresh")
    mc.charger.frozen.add(entity_id)
    await mc.call("start_program", channel=1, program="kwaliteit")
    for _ in range(3):
        await mc.charger.settle(20)
    assert mc.charger.presses() == []
    assert mc.stage() == "afgebroken"
    assert entity_id in mc.reports[0]["outcome"]


async def test_channels_take_turns(mc) -> None:
    """Every channel gets the values of its own cell, alone."""
    await mc.call("start_program", channel=1, program="kwaliteit")
    await mc.call("start_program", channel=2, program="laden")
    await mc.charger.settle(40)
    first, second = mc.charger.presses()
    assert (first["channels"], first["battery_type"]) == ([1], "LiIon")
    assert (first["charge_cutoff_voltage"], first["charge_current"]) == (4200, 1400)
    assert (second["channels"], second["battery_type"]) == ([2], "NiMH")
    assert (second["charge_cutoff_voltage"], second["charge_current"]) == (1650, 1000)
    mc.charger.set(1, status="Done")
    await mc.charger.settle(3)
    assert (mc.stage(1), mc.stage(2)) == ("rust1", "enkel")


@pytest.mark.parametrize(
    ("program", "name"),
    [("laden", "Charge"), ("ontladen", "Discharge"), ("opslag", "Storage"),
     ("cyclus", "Cycle"), ("refresh", "Refresh")],
)  # fmt: skip
async def test_single_program_makes_report(mc, program, name) -> None:
    """Also programs of one step get a report and a notification."""
    await mc.call("start_program", channel=1, program=program)
    await mc.charger.settle()
    assert mc.stage() == "enkel"
    mc.charger.set(1, status="Done")
    await mc.charger.settle(8)
    assert mc.stage() == "idle"
    report = mc.reports[0]
    assert (report["program"], report["outcome"]) == (name, "Done")
    assert report["cell"] == "c1"
    assert report["end"] > report["start"]
    assert mc.notes == [
        (f"MC3000 Ch1: {name} finished", "The report is on the dashboard.")
    ]


async def test_single_program_fault_and_stop(mc) -> None:
    """A fault is reported, a stop by hand is not."""
    await mc.call("start_program", channel=1, program="laden")
    await mc.charger.settle()
    mc.charger.set(1, status="FAULT: reverse polarity")
    await mc.charger.settle(8)
    assert mc.reports[0]["outcome"] == "FAULT: reverse polarity"
    await mc.call("start_program", channel=1, program="laden")
    await mc.charger.settle()
    mc.charger.set(1, status="Standby")
    await mc.charger.tick(61)
    await mc.charger.settle(8)
    assert mc.stage() == "idle"
    assert len(mc.reports) == 1


async def test_ir_alone(mc) -> None:
    """The quick IR test presses its own button and makes no report."""
    await mc.call("start_program", channel=1, program="ir")
    await mc.charger.settle()
    assert [p["ir"] for p in mc.charger.presses()] == [True]
    assert mc.stage() == "idle"
    assert mc.reports == []


async def test_cell_changed_during_test(mc) -> None:
    """The test goes on with the cell it was started with."""
    await mc.call("start_program", channel=1, program="capaciteit")
    await mc.charger.settle()
    await mc.call("choose_cell", channel=1, cell="c2")
    mc.charger.set(1, status="Done")
    await mc.charger.settle(20)
    assert mc.charger.presses()[-1]["battery_type"] == "LiIon"


async def test_start_refused(mc) -> None:
    """Without a cell, a charger or with the old package nothing starts."""
    with pytest.raises(ServiceValidationError, match="choose a cell"):
        await mc.call("start_program", channel=3, program="laden")
    with pytest.raises(ServiceValidationError, match="not in the cell database"):
        await mc.call("choose_cell", channel=3, cell="nope")
    mc.charger.set(1, status="unavailable")
    with pytest.raises(ServiceValidationError, match="not connected"):
        await mc.call("start_program", channel=1, program="laden")
    mc.charger.set(1, status="Standby")
    async_mock_service(mc.hass, "script", "mc3000_kt_fase")
    with pytest.raises(ServiceValidationError, match="old YAML package"):
        await mc.call("start_program", channel=1, program="laden")
    await mc.restart()
    await mc.charger.tick(1)
    assert ir.async_get(mc.hass).async_get_issue("mc3000", "legacy_package")
    await mc.charger.settle()
    assert mc.charger.log == []


async def test_report_fails(mc) -> None:
    """The notification says so."""

    async def fail(_, data) -> str:
        from homeassistant.exceptions import HomeAssistantError

        raise HomeAssistantError("disk full")

    with patch("custom_components.mc3000.controller.async_create_report", fail):
        await mc.call("start_program", channel=1, program="laden")
        await mc.charger.settle()
        mc.charger.set(1, status="Done")
        await mc.charger.settle(8)
    assert "disk full" in mc.notes[0][1]


NICKEL_QUALITY = ["laden1", "rust1", "ontladen", "rust2", "laden2", "rust3", "ir"]


@pytest.mark.parametrize(
    ("program", "self_discharge", "stages"),
    [("kwaliteit", False, NICKEL_QUALITY),
     ("kwaliteit", True, [*NICKEL_QUALITY, "zo_wacht", "zo_meet"]),
     ("capaciteit", False, ["cd"])],
)  # fmt: skip
async def test_nickel_has_no_storage_step(mc, program, self_discharge, stages) -> None:
    """Storage mode would be a break-in: the report follows the last real step."""
    mc.entry.runtime_data.self_discharge = self_discharge
    await mc.call("start_program", channel=2, program=program)
    seen = []
    for _ in range(len(stages) + 2):
        stage = mc.stage(2)
        if stage == "klaar":
            break
        seen.append(stage)
        if stage in ("laden1", "ontladen", "laden2", "cd", "opslag"):
            await mc.charger.settle()
            mc.charger.set(2, status="Done", voltage="1.400")
            await mc.charger.settle(3)
        else:
            await mc.charger.tick(1441 * 60)
            await mc.charger.settle(3)
    await mc.charger.settle(8)
    assert seen == stages
    assert mc.stage(2) == "klaar"
    assert mc.reports[0]["outcome"] == "Done"


@pytest.mark.parametrize("chem", ["NiMH", "NiCd", "Eneloop"])
def test_nickel_capacity_protection(chem) -> None:
    """No break-in after a capacity fault either."""
    assert chem in seq.NO_STORAGE
    fault = "FAULT: capacity protection"
    test = seq.TestState(program="kwaliteit", stage="laden1")
    assert seq.on_fault(test, fault, False, False) == seq.Finish()
    assert seq.on_fault(test, fault, True, False) == seq.Step("zo_wacht", attempt=0)
    test.stage, test.data = "zo_meet", {"cp": 1, "sd0": 1400}
    assert seq.on_timer(test, 1390, 25, None, True, False) == seq.Finish()
    # Lithium still goes to its storage voltage
    test = seq.TestState(program="kwaliteit", stage="laden1")
    assert seq.on_fault(test, fault, False, True) == seq.Step("opslag", attempt=0)


async def test_nickel_restart_before_last_step(mc) -> None:
    """A test started by an older version also ends without the storage step."""
    await mc.call("start_program", channel=2, program="kwaliteit")
    await mc.charger.settle()
    chan = mc.entry.runtime_data.channels[2]
    chan.stage = "ontladen"
    await mc.entry.runtime_data._save()
    await mc.restart(lambda: mc.charger.set(2, status="Discharging", voltage="1.200"))
    await mc.charger.settle()
    assert mc.stage(2) == "ontladen"
    assert len(mc.charger.presses()) == 1  # the discharge is not started again
    mc.charger.set(2, status="Done", voltage="1.000")
    await mc.charger.settle(3)
    assert mc.stage(2) == "rust2"
