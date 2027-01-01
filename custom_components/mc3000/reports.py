"""Runs ha_report.py inside Home Assistant.

The report script also works stand-alone with an access token; here it gets
its states and history straight from Home Assistant instead.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
import logging
from pathlib import Path
import shutil
import threading
from typing import Any

from homeassistant.components.recorder import get_instance, history
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

_LOGGER = logging.getLogger(__name__)

# The script keeps its settings in module globals: one run at a time.
_LOCK = threading.Lock()


class HassSource:
    """Home Assistant data for the report script (called from a worker thread)."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Remember hass."""
        self._hass = hass

    def state(self, entity_id: str) -> dict[str, Any] | None:
        """Return one state in the shape of the REST API."""
        if (state := self._hass.states.get(entity_id)) is None:
            return None
        return {"state": state.state, "attributes": dict(state.attributes)}

    def history(
        self, entity_ids: list[str], start: datetime, end: datetime
    ) -> dict[str, list[tuple[str, str]]]:
        """Return (time, state) per entity from the recorder."""

        def _read() -> dict[str, list[tuple[str, str]]]:
            states = history.get_significant_states(
                self._hass, start, end, entity_ids, no_attributes=True
            )
            return {
                entity_id: [(s.last_changed.isoformat(), s.state) for s in series]
                for entity_id, series in states.items()
            }

        async def _run() -> dict[str, list[tuple[str, str]]]:
            # Database access belongs in the recorder's own executor.
            return await get_instance(self._hass).async_add_executor_job(_read)

        return asyncio.run_coroutine_threadsafe(_run(), self._hass.loop).result()


def _run(hass: HomeAssistant, args: list[str]) -> str | None:
    """Run one report command (worker thread)."""
    from . import ha_report  # noqa: PLC0415  (reads files while importing)

    with _LOCK:
        ha_report.configure(
            hass.config.config_dir,
            HassSource(hass),
            _LOGGER.info,
            hass.config.language,
        )
        try:
            return ha_report.main(args)
        except SystemExit as err:
            raise HomeAssistantError(str(err)) from err
        except Exception as err:
            _LOGGER.exception("MC3000 report command failed")
            raise HomeAssistantError(f"MC3000: {err!r}") from err


async def async_create_report(hass: HomeAssistant, report: dict[str, Any]) -> str | None:
    """Create a report; the keys are the options of the script."""
    # --name=value, so a value starting with "-" is not read as an option
    return await async_run(
        hass,
        *(
            f"--{key}={value.isoformat() if isinstance(value, datetime) else value}"
            for key, value in report.items()
        ),
    )


async def async_sync_github(hass: HomeAssistant) -> None:
    """Fetch the overview page after GitHub has rebuilt it (GitHub mode only)."""

    def _github() -> bool:
        from . import ha_report  # noqa: PLC0415

        return ha_report.STORAGE == "github"

    if await hass.async_add_executor_job(_github):
        await asyncio.sleep(180)
        try:
            await async_run(hass, "--sync-page")
        except HomeAssistantError as err:
            _LOGGER.warning("Could not fetch the reports page: %s", err)


async def async_run(hass: HomeAssistant, *args: str) -> str | None:
    """Run one report command."""
    return await hass.async_add_executor_job(_run, hass, list(args))


def prepare_files(hass: HomeAssistant) -> None:
    """Put the loader of the reports table in /config/www/mc3000."""
    target = Path(hass.config.path("www", "mc3000"))
    target.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(
        Path(__file__).parent / "www" / "rapporten-live.html",
        target / "rapporten-live.html",
    )
