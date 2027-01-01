"""The integration inside a real (test) Home Assistant with a recorder."""

from datetime import timedelta
import json
from pathlib import Path

import pytest
import yaml

from homeassistant.components import persistent_notification as pn
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL, DATA_PANELS
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_mock_service,
)
from pytest_homeassistant.components.recorder.common import (
    async_wait_recording_done,
)

from custom_components import mc3000
from custom_components.mc3000.notifications import async_notify

TYPES = {"p28a": {"name": "Molicel P28A", "cap": 2800, "ir": 20, "v_cut": 2500}}
CELLS = {"c1": {"type": "p28a", "print": "#3", "note": "", "color": "#123456"}}


@pytest.fixture
async def entry(hass: HomeAssistant, tmp_path):
    """Integration set up with its own config folder, phone chosen."""
    hass.config.config_dir = str(tmp_path)
    entry = MockConfigEntry(
        domain="mc3000", options={"notify_entities": ["notify.phone", "notify.gone"]}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def save_cells(hass: HomeAssistant) -> None:
    """Fill the cell database."""
    await hass.services.async_call(
        "mc3000", "save_cells", {"types": TYPES, "cells": CELLS}, blocking=True
    )


async def record_discharge(hass: HomeAssistant, freezer) -> str:
    """Record a 5 h discharge on channel 1; returns the start time."""
    await save_cells(hass)
    await hass.services.async_call(
        "mc3000", "choose_cell", {"channel": 1, "cell": "c1"}, blocking=True
    )
    hass.states.async_set("number.skyrc_mc3000_program_discharge_cutoff_voltage", "2500")
    start = dt_util.utcnow() - timedelta(hours=6)
    pre = "sensor.skyrc_mc3000_ch1_"
    for i in range(51):
        freezer.move_to(start + timedelta(minutes=6 * i))
        last = i == 50
        for suffix, value in {
            "status": "Done" if last else "Discharging",
            "voltage": f"{4.2 - 1.7 * min(i, 49) / 49:.3f}",
            "current": "0" if last else "0.56",
            "capacity": str(int(2700 * i / 50)),
            "temperature": "25",
            "resistance": "22",
            "cycle": "0",
            "elapsed_time": str(i * 360),
        }.items():
            hass.states.async_set(pre + suffix, value)
    await async_wait_recording_done(hass)
    freezer.move_to(start + timedelta(hours=5, minutes=10))
    return (start - timedelta(minutes=1)).isoformat()


async def test_report_without_token(hass, entry, freezer, tmp_path) -> None:
    """History -> report files, named and rated from the cell database."""
    assert not (tmp_path / "secrets.yaml").exists()
    start = await record_discharge(hass, freezer)
    result = await hass.services.async_call(
        "mc3000", "create_report",
        {"channel": 1, "start": start, "battery": "unknown", "program": "Capaciteitstest",
         "outcome": "Done", "extra": "ir=21;log=ontladen|klaar"},
        blocking=True, return_response=True,
    )
    assert result["success"], result
    reports = tmp_path / "www/mc3000"
    index = json.loads((reports / "reports.json").read_text())["reports"]
    assert len(index) == 1
    report = index[0]
    assert report["tag"] == result["report"]
    assert report["battery"] == "Molicel P28A · #3"
    assert report["cell"]["id"] == "c1"
    assert report["discharged_mah"] == 2646  # last value while discharging
    assert report["soh_capacity_percent"] == 94
    assert report["metingen"]["ir"] == 21
    for ext in ("json", "svg", "csv", "md"):
        assert (reports / f"reports/{report['tag']}.{ext}").stat().st_size > 100
    assert report["tag"] in (reports / "rapporten.html").read_text()

    await hass.services.async_call("mc3000", "rebuild_reports", {"force": True}, blocking=True)
    again = json.loads((reports / "reports.json").read_text())["reports"]
    assert [(r["tag"], r["discharged_mah"]) for r in again] == [(report["tag"], 2646)]

    await hass.services.async_call("mc3000", "delete_report", {"tag": report["tag"]}, blocking=True)
    assert json.loads((reports / "reports.json").read_text())["reports"] == []
    assert list((reports / "reports").iterdir()) == []


async def test_report_without_data(hass, entry) -> None:
    """The error is returned to the script, or raised without response."""
    data = {"channel": 2, "start": dt_util.utcnow().isoformat(), "battery": "-x"}
    result = await hass.services.async_call(
        "mc3000", "create_report", data, blocking=True, return_response=True
    )
    assert not result["success"] and "no data for channel 2" in result["error"]
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("mc3000", "create_report", data, blocking=True)


async def test_github_mode_needs_github_token_only(hass, entry, tmp_path) -> None:
    """Settings are read on every run; no HA token is asked for."""
    (tmp_path / "mc3000_settings.yaml").write_text("github_repo: a/b\n")
    result = await hass.services.async_call(
        "mc3000", "create_report", {"channel": 1, "start": dt_util.utcnow().isoformat()},
        blocking=True, return_response=True,
    )
    assert "no GitHub token" in result["error"]


async def test_cell_backup_and_restore(hass, entry, tmp_path) -> None:
    """Every change is backed up; the backup can be put back."""
    file = tmp_path / "mc3000_cellen.json"
    await hass.services.async_call("mc3000", "backup_cells", {}, blocking=True)
    assert not file.exists()  # nothing to save, and never overwrite a good backup
    await save_cells(hass)
    backup = json.loads(file.read_text())
    assert (backup["types"], backup["cells"]) == (TYPES, CELLS)
    entry.runtime_data.db.cells = {}
    await hass.services.async_call("mc3000", "restore_cells", {}, blocking=True)
    state = hass.states.get("sensor.mc3000_cells")
    assert state.state == "1"
    assert state.attributes["cells"] == CELLS
    file.write_text("{")
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("mc3000", "restore_cells", {}, blocking=True)
    assert hass.states.get("sensor.mc3000_cells").state == "1"


async def test_cells_of_the_old_package_are_imported(hass, tmp_path) -> None:
    """The backup file of the YAML package fills an empty database."""
    hass.config.config_dir = str(tmp_path)
    (tmp_path / "mc3000_cellen.json").write_text(
        json.dumps({"types": TYPES, "cells": CELLS, "saved": "2026-01-01"})
    )
    entry = MockConfigEntry(domain="mc3000")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert hass.states.get("sensor.mc3000_cells").attributes["cells"] == CELLS


async def test_notify(hass, entry) -> None:
    """Chosen phones get the message; otherwise Home Assistant shows it."""
    calls = async_mock_service(hass, "notify", "send_message")
    created = []
    pn.async_register_callback(hass, lambda kind, data: created.append(kind))
    created.clear()
    hass.states.async_set("notify.phone", "unknown")
    await async_notify(hass, "T", "M")
    assert [dict(c.data) for c in calls] == [
        {"entity_id": "notify.phone", "title": "T", "message": "M"}
    ]
    assert not created
    hass.config_entries.async_update_entry(entry, options={})
    await async_notify(hass, "T", "M")
    assert len(calls) == 1 and created


async def test_page_in_sidebar(hass, entry, hass_client_no_auth) -> None:
    """The page is there, its files load, and it goes away on unload."""
    panel = hass.data[DATA_PANELS]["mc3000"]
    custom = panel.config["_panel_custom"]
    assert custom["name"] == "mc3000-panel"
    response = await (await hass_client_no_auth()).get(custom["module_url"])
    assert response.status == 200
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert "mc3000" not in hass.data[DATA_PANELS]


async def test_texts(hass, entry) -> None:
    """Every language has the same texts, and the card the same stages."""
    folder = Path(mc3000.__file__).parent

    def keys(node, path=()):
        if not isinstance(node, dict):
            return {path}
        return set().union(*(keys(v, (*path, k)) for k, v in node.items()))

    texts = {
        lang: json.loads((folder / f"translations/{lang}.json").read_text())
        for lang in ("en", "sv", "nl")
    }
    assert keys(texts["en"]) == keys(texts["sv"]) == keys(texts["nl"])
    services = yaml.safe_load((folder / "services.yaml").read_text())
    assert set(services) == set(texts["en"]["services"])
    for name, service in services.items():
        fields = (service or {}).get("fields", {})
        assert set(fields) == set(texts["en"]["services"][name].get("fields", {}))
    options = hass.states.get("sensor.mc3000_ch1_test").attributes["options"]
    assert set(options) == set(
        texts["en"]["entity"]["sensor"]["test"]["state"]
    )


async def test_card_served_and_loaded(hass, entry, hass_client_no_auth) -> None:
    """The card URL is on every page and works, and goes away on unload."""
    urls = [u for u in hass.data[DATA_EXTRA_MODULE_URL].urls if "mc3000" in u]
    assert len(urls) == 1
    client = await hass_client_no_auth()
    for url in (urls[0], urls[0].replace("mc3000-card.js", "mc3000-i18n.js?v=2.0.0")):
        response = await client.get(url)
        assert response.status == 200
        assert "javascript" in response.headers["Content-Type"]
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not [u for u in hass.data[DATA_EXTRA_MODULE_URL].urls if "mc3000" in u]


async def test_reports_served_without_www_folder(hass, entry, hass_client_no_auth) -> None:
    """A new Home Assistant has no www folder; the reports still open."""
    client = await hass_client_no_auth()
    for name in ("reports.json", "rapporten.html", "rapporten-live.html"):
        assert (await client.get(f"/local/mc3000/{name}")).status == 200
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert (await client.get("/local/mc3000/reports.json")).status == 200


async def test_config_and_options_flow(hass, tmp_path) -> None:
    """Add, refuse a second one, change the phones."""
    hass.config.config_dir = str(tmp_path)
    flow = await hass.config_entries.flow.async_init("mc3000", context={"source": "user"})
    done = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"notify_entities": ["notify.phone"]}
    )
    await hass.async_block_till_done()
    entry = done["result"]
    assert entry.options == {"notify_entities": ["notify.phone"]}
    second = await hass.config_entries.flow.async_init("mc3000", context={"source": "user"})
    assert second["reason"] == "single_instance_allowed"
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(flow["flow_id"], {})
    assert entry.options == {}
