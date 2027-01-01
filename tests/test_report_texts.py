"""Reports in the language of Home Assistant."""

from datetime import datetime, timedelta
import string

import pytest

from custom_components.mc3000 import (
    build_reports_page as page,
    ha_report,
    report_texts,
    sequence as seq,
)
from custom_components.mc3000.messages import TEXTS as MESSAGES

DUTCH = ("niet", "geen", "laden", "spanning", "stroom", "lader", "Goed", "Onbepaald", "Cel:", "kleur")


def fields(template: str) -> list[str]:
    """Names of the values in a template."""
    return sorted({f[1] for f in string.Formatter().parse(template) if f[1]})


def test_texts_complete() -> None:
    """Every text exists in every language, with the same values."""
    for key, texts in report_texts.TEXTS.items():
        assert len(texts) == 3 and all(texts), key
        assert len({tuple(fields(t)) for t in texts}) == 1, key
        if key.startswith("note."):  # separators of --extra
            assert not any(c in t for t in texts for c in ";|"), key
    assert set(page.TEXTS) == set(MESSAGES) == set(report_texts.LANGUAGES)
    for texts in page.TEXTS.values():
        assert texts.keys() == page.TEXTS["en"].keys()
    for language in report_texts.LANGUAGES:
        for code in (*ha_report.VERDICTS, "unk"):
            assert page.TEXTS[language][code] == report_texts.text(language, f"v.{code}")


@pytest.mark.parametrize(
    ("name", "expected"),
    [("laden", "Laddning"), ("Kwaliteitstest", "Kvalitetstest"), ("Charge", "Laddning"),
     ("My own test", "My own test")],
)  # fmt: skip
def test_program_name(name, expected) -> None:
    """From the key or any language; names typed by the user stay."""
    assert report_texts.program_name("sv-SE", name) == expected


def test_notes_and_log() -> None:
    """Notes are codes in the sequence and texts in the report."""
    test = seq.TestState(program="kwaliteit", stage="laden1")
    seq.on_fault(test, "FAULT: capacity protection", True)
    note = report_texts.note_text("sv", test.notes[0])
    assert note.startswith("Capacity protection i steget laddning 1:")
    assert report_texts.note_text("sv", "Oude notitie: tekst") == "Oude notitie: tekst"
    log = report_texts.log_text("sv", "laden1 01-01 10:00 → FOUT capacity protection → zo_wacht 01-01 11:00")
    assert log == (
        "laddning 1 01-01 10:00 → FEL capacity protection → vila före självurladdning 01-01 11:00"
    )


class Source:
    """A recorded charge (CC, CV), rest and discharge; or only its charge."""

    def __init__(self, start: datetime, charge_only: bool) -> None:
        """Make the measurements."""
        self.rows = []
        for i in range(60 if charge_only else 200):
            if i < 60:
                row = ("Charging", min(3.5 + i * 0.02, 4.2), 1.4 if i < 36 else 1.4 * 0.9 ** (i - 35), i * 40)
            elif i < 65:
                row = ("Paused", 4.15, 0, 2360)
            else:
                row = ("Discharging", 4.1 - (i - 65) * 0.012, 0.56, (i - 65) * 18)
            self.rows.append((start + timedelta(minutes=2 * i), *row))

    def state(self, entity_id: str) -> dict | None:
        """Program settings."""
        value = {"charge_cutoff_voltage": 4200, "discharge_cutoff_voltage": 2500, "charge_end_current": 140,
                 "time_cutoff": 120, "capacity": 3500, "temperature_cutoff": 45}  # fmt: skip
        name = entity_id.removeprefix("number.skyrc_mc3000_program_")
        return {"state": str(value[name])} if name in value else None

    def history(self, entity_ids, start, end) -> dict:
        """Recorded values."""
        out = {}
        for entity_id in entity_ids:
            name = entity_id.removeprefix("sensor.skyrc_mc3000_ch1_")
            out[entity_id] = [
                (t.isoformat(), {"status": s, "voltage": f"{v:.3f}", "current": f"{a:.3f}", "capacity": str(c),
                                 "temperature": str(25 + (c // 200 if s == "Charging" else 3)), "resistance": "45",
                                 "cycle": "0", "elapsed_time": "1"}[name])
                for t, s, v, a, c in self.rows if start <= t <= end
            ]  # fmt: skip
        return out


OUTCOMES = [
    "Done", "FAULT: time protection", "FAULT: capacity protection", "FAULT: battery temperature too high",
    "FAULT: connection break", "FAULT: reverse polarity", seq.STOPPED,
]  # fmt: skip
EXTRA = {"ir": 52, "v_vol": 4195, "v_rust": 4050, "v_leeg": 3100, "sd0": 3700, "sd": 25,
         "notes": ["capacity:laden1", "time:ontladen"],
         "log": "laden1 01-01 10:00 → FOUT time protection → opslag 01-01 12:00"}  # fmt: skip


def make(tmp_path, language: str, outcome: str, charge_only: bool = False) -> dict:
    """One report in a language."""
    start = datetime(2026, 11, 1, 10).astimezone()
    ha_report.configure(str(tmp_path), Source(start, charge_only), lambda _: None, language)
    return ha_report.build_report(
        "", None, 1, start, start + timedelta(hours=9), "Cell", 2800, 20, "laden", outcome, extra=EXTRA,
        note=ha_report.tr("rebuilt", stamp="x"),
        cell={"id": "c1", "type_name": "P28A", "print": "#3", "note": "", "color": "#123456"},
    )  # fmt: skip


@pytest.mark.parametrize("charge_only", [True, False])
@pytest.mark.parametrize("outcome", OUTCOMES)
def test_no_dutch_left(tmp_path, outcome, charge_only) -> None:
    """Every kind of end, in full text and chart; the same verdict in each language."""
    codes = set()
    for language in report_texts.LANGUAGES:
        rep = make(tmp_path, language, outcome, charge_only)
        data = rep["data"]
        codes.add((data["verdict_code"], data["verdict_hint"]))
        assert (data["language"], data["program_key"]) == (language, "laden")
        texts = rep["body"].split("<details>")[0] + rep["svg"].decode()
        assert "{" not in texts.replace("{CHART}", "")
        found = [word for word in DUTCH if word in texts]
        assert bool(found) == (language == "nl"), found
    assert len(codes) == 1


def test_language_change_rebuilds(tmp_path) -> None:
    """Without force only reports in another language are made again."""
    rep = make(tmp_path, "nl", "Done")
    rep["data"].pop("language")  # as made by an older version
    ha_report.save_local(rep)
    made = []
    for language in ("nl", "sv", "sv"):
        ha_report.configure(str(tmp_path), ha_report.HA_SOURCE, made.append, language)
        ha_report.main(["--rebuild-all"])
    assert [m for m in made if m.startswith("rebuild finished")] == [
        "rebuild finished: 0 rebuilt, 1 skipped, 0 failed",
        "rebuild finished: 1 rebuilt, 0 skipped, 0 failed",
        "rebuild finished: 0 rebuilt, 1 skipped, 0 failed",
    ]
    table = (tmp_path / "www/mc3000/rapporten.html").read_text()
    assert "Mäthistorik" in table and "Slutsats" in table and "GitHub" not in table


@pytest.mark.parametrize(
    ("verdict", "label", "css"),
    [("Goed", "Bra", "v-goed"), ("Slecht / afkeuren", "Dålig / kassera", "v-slecht"),
     ("Onbepaald", "Obestämt", ""), ("Onbepaald (aanwijzing: matig)", "Obestämt (pekar mot: svag)", "")],
)  # fmt: skip
def test_table_old_report(verdict, label, css) -> None:
    """The table translates the verdict of reports that only have Dutch text."""
    entry = {"tag": "t", "battery": "b", "program": "Laden", "channel": 1, "start": "s", "end": "e",
             "status": "Done", "cycles": 0, "verdict": verdict}  # fmt: skip
    assert f'<td class="verdict {css}">{label}</td>' in page.build_page([entry], "sv")
