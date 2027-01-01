"""SkyRC MC3000: dashboard, cell database, test sequence and reports.

The charger itself is an ESPHome device (esphome/SkyRC-MC3000.yaml).
"""

from __future__ import annotations

import logging
from pathlib import Path

import voluptuous as vol

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import DOMAIN, PROGRAMS
from .controller import Controller
from .reports import async_create_report, async_run, prepare_files

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.SENSOR, Platform.SWITCH]
PANEL = DOMAIN

type Mc3000ConfigEntry = ConfigEntry[Controller]

CHANNEL = {
    vol.Required("channel"): vol.All(vol.Coerce(int), vol.Range(min=1, max=4))
}
START_SCHEMA = vol.Schema({**CHANNEL, vol.Required("program"): vol.In(PROGRAMS)})
CELL_SCHEMA = vol.Schema({**CHANNEL, vol.Optional("cell", default=""): cv.string})
SAVE_SCHEMA = vol.Schema(
    {vol.Required("types"): {cv.string: dict}, vol.Required("cells"): {cv.string: dict}}
)
CREATE_REPORT_SCHEMA = vol.Schema(
    {
        **CHANNEL,
        vol.Required("start"): cv.datetime,
        vol.Optional("end"): cv.datetime,
        vol.Optional("battery", default=""): cv.string,
        vol.Optional("rated", default=0): vol.Coerce(float),
        vol.Optional("program", default="Unknown"): cv.string,
        vol.Optional("outcome", default="Done"): cv.string,
        vol.Optional("cell", default=""): cv.string,
        vol.Optional("extra", default=""): cv.string,
    }
)
DELETE_REPORT_SCHEMA = vol.Schema(
    {vol.Required("tag"): cv.matches_regex(r"^[A-Za-z0-9._-]{1,120}$")}
)
REBUILD_SCHEMA = vol.Schema({vol.Optional("force", default=False): cv.boolean})
EMPTY_SCHEMA = vol.Schema({})


async def _www_url(hass: HomeAssistant) -> str:
    """URL of the frontend files; the version makes browsers reload them."""
    integration = await async_get_integration(hass, DOMAIN)
    return f"/{DOMAIN}_static/{integration.version}"


def _controller(hass: HomeAssistant) -> Controller:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            return entry.runtime_data
    raise ServiceValidationError(
        translation_domain=DOMAIN, translation_key="not_loaded"
    )


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the frontend files and register the actions."""
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                await _www_url(hass), str(Path(__file__).parent / "www"), False
            )
        ]
    )

    async def start_program(call: ServiceCall) -> None:
        await _controller(hass).async_start_program(
            call.data["channel"], call.data["program"]
        )

    async def stop_program(call: ServiceCall) -> None:
        await _controller(hass).async_stop_program(call.data["channel"])

    async def choose_cell(call: ServiceCall) -> None:
        await _controller(hass).async_choose_cell(
            call.data["channel"], call.data["cell"]
        )

    async def save_cells(call: ServiceCall) -> None:
        await _controller(hass).async_save_cells(
            {k: dict(v) for k, v in call.data["types"].items()},
            {k: dict(v) for k, v in call.data["cells"].items()},
        )

    async def backup_cells(call: ServiceCall) -> None:
        await _controller(hass).async_backup()

    async def restore_cells(call: ServiceCall) -> None:
        await _controller(hass).async_restore()

    async def create_report(call: ServiceCall) -> ServiceResponse:
        try:
            report = await async_create_report(hass, dict(call.data))
        except HomeAssistantError as err:
            if not call.return_response:
                raise
            return {"success": False, "error": str(err)}
        return {"success": True, "report": report}

    async def delete_report(call: ServiceCall) -> None:
        await async_run(hass, "--delete", call.data["tag"])

    async def sync_reports(call: ServiceCall) -> None:
        await async_run(hass, "--sync-page")

    async def rebuild_reports(call: ServiceCall) -> None:
        await async_run(
            hass, "--rebuild-all", *(["--force"] if call.data["force"] else [])
        )

    for handler, schema in (
        (start_program, START_SCHEMA),
        (stop_program, vol.Schema(CHANNEL)),
        (choose_cell, CELL_SCHEMA),
        (save_cells, SAVE_SCHEMA),
        (backup_cells, EMPTY_SCHEMA),
        (restore_cells, EMPTY_SCHEMA),
        (delete_report, DELETE_REPORT_SCHEMA),
        (sync_reports, EMPTY_SCHEMA),
        (rebuild_reports, REBUILD_SCHEMA),
    ):
        hass.services.async_register(DOMAIN, handler.__name__, handler, schema)
    hass.services.async_register(
        DOMAIN,
        "create_report",
        create_report,
        CREATE_REPORT_SCHEMA,
        SupportsResponse.OPTIONAL,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: Mc3000ConfigEntry) -> bool:
    """Start the controller, add the sidebar page and load the card."""
    await hass.async_add_executor_job(prepare_files, hass)
    # Home Assistant only serves /local if the www folder existed at startup
    if not any(r.canonical == "/local" for r in hass.http.app.router.resources()):
        await hass.http.async_register_static_paths(
            [StaticPathConfig("/local", hass.config.path("www"), False)]
        )
    try:
        # Write the (possibly empty) index, so the reports always open
        await async_run(hass, "--init")
    except HomeAssistantError as err:
        _LOGGER.warning("Could not write the reports index: %s", err)

    controller = entry.runtime_data = Controller(hass, entry)
    await controller.async_load()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await controller.async_start()

    www = await _www_url(hass)
    frontend.add_extra_js_url(hass, f"{www}/mc3000-card.js")
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL,
        webcomponent_name="mc3000-panel",
        sidebar_title="MC3000",
        sidebar_icon="mdi:battery-charging-high",
        module_url=f"{www}/mc3000-panel.js",
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: Mc3000ConfigEntry) -> bool:
    """Stop the controller and remove the page."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    entry.runtime_data.async_shutdown()
    frontend.async_remove_panel(hass, PANEL)
    frontend.remove_extra_js_url(hass, f"{await _www_url(hass)}/mc3000-card.js")
    return True
