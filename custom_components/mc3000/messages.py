"""Notification texts."""

from __future__ import annotations

from typing import Any

TEXTS = {
    "en": {
        "done": ("{program} finished", "The report is on the dashboard."),
        "aborted": ("{program} aborted", "{outcome}. The report is on the dashboard."),
        "report_failed": ("{program}: no report", "{outcome}. Report failed: {reason}"),
        "not_started": ("program not started", "{reason}"),
    },
    "sv": {
        "done": ("{program} klart", "Rapporten finns på dashboarden."),
        "aborted": ("{program} avbrutet", "{outcome}. Rapporten finns på dashboarden."),
        "report_failed": (
            "{program}: ingen rapport",
            "{outcome}. Rapporten misslyckades: {reason}",
        ),
        "not_started": ("programmet startade inte", "{reason}"),
    },
    "nl": {
        "done": ("{program} klaar", "Het rapport staat op het dashboard."),
        "aborted": (
            "{program} afgebroken",
            "{outcome}. Het rapport staat op het dashboard.",
        ),
        "report_failed": (
            "{program}: geen rapport",
            "{outcome}. Rapport mislukt: {reason}",
        ),
        "not_started": ("programma niet gestart", "{reason}"),
    },
}


def message(language: str, key: str, channel: int, **values: Any) -> tuple[str, str]:
    """Title and text in the language of Home Assistant."""
    texts = TEXTS.get(language.split("-")[0], TEXTS["en"])
    title, text = texts[key]
    return f"MC3000 Ch{channel}: {title.format(**values)}", text.format(**values)
