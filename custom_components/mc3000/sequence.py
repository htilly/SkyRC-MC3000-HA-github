"""Decisions of the multi-step tests: what comes after a finished, failed or
timed step. No Home Assistant code here; controller.py carries them out.

  kwaliteit   laden1, rust1, ontladen, rust2, laden2, rust3, ir, opslag,
              (zo_wacht, zo_meet: self-discharge), report
  capaciteit  cd (charge + discharge), opslag, report

NiMH, NiCd and Eneloop have no storage voltage (the charger would run a
break-in instead): their tests leave out opslag.

On a fault: temperature -> cool down (koelen) to 32 C, resume with 25 % less
current (2x); time protection -> pause (pauze) and resume once, then carry on;
capacity protection -> no more charging, self-discharge test, storage; supply
fault -> pause and resume (2x); anything else -> abort with a report.
"""

from __future__ import annotations

from dataclasses import dataclass, field

CHARGER_STAGES = {"laden1", "laden2", "ontladen", "opslag", "cd"}
# Minutes until the timer of a stage that waits
WAIT_MINUTES = {
    "rust1": 30, "rust2": 30, "rust3": 30, "ir": 3, "zo_wacht": 60, "zo_meet": 1440,
    "koelen": 15, "pauze": 15,
}  # fmt: skip
# Chemistries for which the charger's storage mode is a break-in
NO_STORAGE = ("NiMH", "NiCd", "Eneloop")
TEST_PROGRAMS = ("kwaliteit", "capaciteit")
FIRST_STAGE = {"kwaliteit": "laden1", "capaciteit": "cd"}
COOL_ENOUGH_C = 32
STOPPED_BY_HEAT_C = 43

STOPPED = "Stopped (manual, safety stop or battery removed)"


@dataclass
class TestState:
    """Progress of a test on one channel."""

    __test__ = False  # not a pytest class

    program: str = ""
    stage: str = ""
    attempt: int = 0
    resume: str = ""
    factor: float = 1
    data: dict[str, int] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)  # report_texts.note_text()
    log: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Step:
    """Go to a stage. None = keep the current value."""

    stage: str
    attempt: int | None = None
    resume: str | None = None
    factor: float | None = None


@dataclass(frozen=True)
class Finish:
    """End the test with a report."""

    outcome: str = "Done"
    aborted: bool = False


def sequence(program: str, self_discharge: bool, storage: bool = True) -> list[str]:
    """Stages of a test in order."""
    end = ("opslag",) if storage else ()
    if program == "kwaliteit":
        return [
            "laden1", "rust1", "ontladen", "rust2", "laden2", "rust3", "ir", *end,
            *(("zo_wacht", "zo_meet") if self_discharge else ()),
        ]  # fmt: skip
    return ["cd", *end]


def _next(test: TestState, self_discharge: bool, storage: bool) -> Step | Finish:
    stages = sequence(test.program, self_discharge, storage)
    if (
        storage
        and test.stage == "zo_meet"
        and "cp" in test.data
        and not any(line.startswith("opslag ") for line in test.log)
    ):
        following = "opslag"  # capacity protection skipped it
    elif test.stage == "opslag" and "sd" in test.data:
        following = None
    elif test.stage in stages[:-1]:
        following = stages[stages.index(test.stage) + 1]
    else:
        following = None
    return Step(following, attempt=0, factor=1) if following else Finish()


def on_done(
    test: TestState, mv: int | None, self_discharge: bool, storage: bool = True
) -> Step | Finish:
    """The charger finished its step."""
    following = _next(test, self_discharge, storage)
    if test.stage == "laden1" and mv is not None:
        test.data["v_vol"] = mv
    return following


def on_timer(
    test: TestState,
    mv: int,
    temp: float,
    ir: int | None,
    self_discharge: bool,
    storage: bool = True,
) -> Step | Finish:
    """The waiting time of the stage is over."""
    if test.stage == "koelen" and temp > COOL_ENOUGH_C:
        return Step("koelen")
    if test.stage in ("koelen", "pauze"):
        return Step(test.resume or "opslag")
    following = _next(test, self_discharge, storage)
    if test.stage == "rust1":
        test.data["v_rust"] = mv
    elif test.stage == "rust2":
        test.data["v_leeg"] = mv
    elif test.stage == "ir" and ir is not None:
        test.data["ir"] = ir
    elif test.stage == "zo_wacht":
        test.data["sd0"] = mv
    elif test.stage == "zo_meet":
        test.data["sd"] = max(test.data.get("sd0", mv) - mv, 0)
    return following


def _cool_down(test: TestState) -> Step:
    return Step(
        "koelen",
        attempt=test.attempt + 1,
        resume=test.stage,
        factor=round(max(test.factor * 0.75, 0.5), 2),
    )


def _pause(test: TestState) -> Step:
    return Step("pauze", attempt=test.attempt + 1, resume=test.stage)


def on_fault(
    test: TestState, fault: str, self_discharge: bool, storage: bool = True
) -> Step | Finish:
    """The charger stopped its step with a FAULT status."""
    test.log.append(f"FOUT {fault.replace('FAULT: ', '')}")
    if "capacity protection" in fault and test.stage != "opslag":
        test.data["cp"] = 1
        test.notes.append(f"capacity:{test.stage}")
        stages = sequence(test.program, self_discharge, storage)
        for stage in ("zo_wacht", "opslag"):
            if stage in stages:
                return Step(stage, attempt=0)
        return Finish()
    if "temperature" in fault and test.attempt < 2:
        return _cool_down(test)
    if "time protection" in fault:
        if test.attempt < 1 and test.stage != "opslag":
            return _pause(test)
        test.notes.append(f"time:{test.stage}")
        return _next(test, self_discharge, storage)
    if ("input voltage" in fault or "MCP3424" in fault) and test.attempt < 2:
        return _pause(test)
    return Finish(fault, aborted=True)


def on_stopped(test: TestState, temp: float) -> Step | Finish:
    """The channel was stopped: the ESP's heat stop, or by hand."""
    if temp >= STOPPED_BY_HEAT_C and test.attempt < 2:
        return _cool_down(test)
    return Finish(STOPPED, aborted=True)
