"""The Python values equal the former Jinja template's for every kind of cell."""

import itertools
import json
from pathlib import Path
import shutil

from homeassistant.helpers.template import Template, async_load_custom_templates

from custom_components.mc3000.params import V_MAX, cell_params

LEGACY = Path(__file__).parent / "legacy"
NAMES = {
    "bt": "battery_type", "mode": "mode", "cycle_mode": "cycle_mode",
    "caplimit": "capacity_limit", "chg": "charge_current", "dis": "discharge_current",
    "endc": "charge_end_current", "v_max": "charge_cutoff", "v_cut": "discharge_cutoff",
    "v_store": "storage_voltage", "tcut": "time_cutoff", "temp": "temperature_cutoff",
}  # fmt: skip


async def test_same_as_template(hass, tmp_path) -> None:
    """Compare over capacities, chemistries, modes and current factors."""
    hass.config.config_dir = str(tmp_path)
    (tmp_path / "custom_templates").mkdir()
    shutil.copy(LEGACY / "mc3000.jinja", tmp_path / "custom_templates")
    await async_load_custom_templates(hass)

    types = {}
    for cap, std, chem in itertools.product(
        (100, 350, 700, 1100, 2000, 2500, 2850, 3350, 5000, 6250, 20000, 30000),
        (None, 0, 490, 1375, 3400),
        V_MAX,
    ):
        types[f"t{len(types)}"] = {"name": "x", "cap": cap, "chg_std": std, "chem": chem}
    for extra in (
        {}, {"cap": "2600"}, {"cap": "x"}, {"cap": 2500.0, "chem": None},
        {"cap": 3000, "v_cut": 2000, "v_max": 4100, "v_store": 3600},
        {"cap": 3000, "v_cut": 2800, "chem": "LiFe", "v_max": 3500},
    ):
        types[f"t{len(types)}"] = {"name": "x", **extra}
    # The template failed on absent keys; the card always stored all of them
    keys = ("chem", "cap", "chg_std", "v_max", "v_cut", "v_store", "ir")
    types = {k: dict.fromkeys(keys) | v for k, v in types.items()}
    hass.states.async_set(
        "sensor.mc3000_cellen", "1",
        {"types": types, "cells": {k: {"type": k} for k in types}},
    )  # fmt: skip
    template = Template(
        "{% from 'mc3000.jinja' import mc3000_params %}{% for m in modes %}"
        "{% for f in factors %}{{ mc3000_params(cell, m, f) }}\n{% endfor %}{% endfor %}",
        hass,
    )
    modes = ("laden", "ontladen", "opslag", "cd", "cyclus", "refresh", "ir")
    factors = (1, 0.75, 0.56, 0.5)
    for key, cell_type in types.items():
        text = template.async_render(
            {"cell": key, "modes": modes, "factors": factors}, parse_result=False
        )
        lines = [json.loads(line) for line in text.splitlines() if line.strip()]
        combos = list(itertools.product(modes, factors))
        assert len(lines) == len(combos)
        for (mode, factor), old in zip(combos, lines, strict=True):
            new = cell_params(cell_type, mode, factor)
            assert {k: old[k] for k in NAMES} == {
                k: getattr(new, v) for k, v in NAMES.items()
            }, (cell_type, mode, factor)
            assert old["dis_end"] == new.discharge_current
