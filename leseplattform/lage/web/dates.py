"""Deutsche Datumsangaben für die Oberfläche."""
from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Berlin")
WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
          "September", "Oktober", "November", "Dezember"]
MONTHS_SHORT = ["Jan.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli", "Aug.",
                "Sept.", "Okt.", "Nov.", "Dez."]


def long_date(value: datetime) -> str:
    d = value.astimezone(TZ)
    return f"{WEEKDAYS[d.weekday()]}, {d.day}. {MONTHS[d.month - 1]} {d.year}"


def short_date(value: datetime) -> str:
    d = value.astimezone(TZ)
    return f"{d.day}. {MONTHS_SHORT[d.month - 1]} {d.year}"


def relative(value: datetime | None, now: datetime | None = None) -> str:
    if value is None:
        return "ohne Datum"
    now = (now or datetime.now(timezone.utc)).astimezone(TZ)
    d = value.astimezone(TZ)
    days = (now.date() - d.date()).days
    hours = (now - d).total_seconds() / 3600
    if days <= 0:
        # Quellen mit reinem Datum (00:00 Uhr) sollen nicht „vor 21 Std.“ heißen
        utc = value.astimezone(timezone.utc)
        if (utc.hour, utc.minute, utc.second) == (0, 0, 0) or hours < 0:
            return "heute"
        return "vor 1 Std." if hours < 1.5 else f"vor {round(hours)} Std."
    if days == 1:
        return "gestern"
    if days < 7:
        return f"vor {days} Tagen"
    return short_date(value)
