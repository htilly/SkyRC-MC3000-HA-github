"""Charger program values for one cell and program.

Same rules as params() in www/mc3000-card.js, keep both in step:
  charge      = min(datasheet standard charge, 0.5C, 2 A), 50 mA steps
  discharge   = 0.2C (IEC 61960 capacity test), 50 mA steps, 0.1-2.0 A
  end current = C/20 (min 50 mA), discharge end current = discharge current
  capacity limit = 1.25 x rated (safety stop, not the cell capacity)
  time limit: charge 2 x the CC time + 2 h (aged cells have CV tails of 3 h+),
              discharge 1.3 x + 30 min (max 24 h)
`factor` (0.5-1) lowers both currents, used after a temperature fault.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any

V_MAX = {
    "LiIon": 4200, "LiFe": 3600, "LiIon 4.35V": 4350, "LTO": 2850, "NiMH": 1650,
    "NiCd": 1650, "Eneloop": 1650, "NiZn": 1900, "RAM": 1650,
}  # fmt: skip
V_CUT = {
    "LiIon": 2500, "LiFe": 2500, "LiIon 4.35V": 3000, "LTO": 1800, "NiMH": 1000,
    "NiCd": 1000, "Eneloop": 1000, "NiZn": 1200, "RAM": 900,
}  # fmt: skip
V_STORE = {"LiIon": 3700, "LiFe": 3300, "LiIon 4.35V": 3800, "LTO": 2400}
MODES = {
    "laden": "Charge", "ontladen": "Discharge", "opslag": "Storage/Break-in",
    "cd": "Cycle", "cyclus": "Cycle", "refresh": "Refresh",
}  # fmt: skip


@dataclass(frozen=True)
class Params:
    """Values for the ESP's program entities (mA, mV, mAh, min, deg C)."""

    battery_type: str
    mode: str
    cycle_mode: str
    capacity_limit: int
    charge_current: int
    discharge_current: int
    charge_end_current: int
    charge_cutoff: int
    discharge_cutoff: int
    storage_voltage: int
    time_cutoff: int
    temperature_cutoff: int = 45


def _int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError, OverflowError):
        return default


def cell_params(cell_type: dict[str, Any], mode: str, factor: float = 1) -> Params:
    """Program values for a cell type."""
    chem = cell_type.get("chem") or "LiIon"
    factor = min(max(factor, 0.5), 1)
    cap = _int(cell_type.get("cap"), 2000)
    std = _int(cell_type.get("chg_std"))
    charge = max(
        round(min(std if std > 0 else cap * 0.5, cap * 0.5, 2000) * factor / 50) * 50,
        100,
    )
    discharge = min(max(round(cap * 0.2 * factor / 50) * 50, 100), 2000)
    v_cut = _int(cell_type.get("v_cut")) or V_CUT.get(chem, 2500)
    if chem == "LiIon":
        v_cut = max(v_cut, 2500)
    t_charge = cap / charge * 60 * 2 + 120
    t_discharge = cap / discharge * 60 * 1.3 + 30
    limit = {"laden": t_charge, "ontladen": t_discharge}.get(
        mode, max(t_charge, t_discharge)
    )
    return Params(
        battery_type=chem,
        mode=MODES.get(mode, "Charge"),
        cycle_mode="C>D" if mode == "cd" else "C>D>C",
        capacity_limit=min(math.ceil(cap * 1.25 / 100) * 100, 20000),
        charge_current=charge,
        discharge_current=discharge,
        charge_end_current=max(round(cap / 20 / 10) * 10, 50),
        charge_cutoff=_int(cell_type.get("v_max")) or V_MAX.get(chem, 4200),
        discharge_cutoff=v_cut,
        storage_voltage=_int(cell_type.get("v_store")) or V_STORE.get(chem, 0),
        time_cutoff=min(max(math.ceil(limit / 10) * 10, 60), 1440),
    )
