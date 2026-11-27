"""Převod relativních časů ``D±N`` na absolutní FHIR dateTime.

FHIR neumí relativní čas. Používá se dokumentovaný anchor z
``spec/dataset.json``. Původní hodnota se vždy ukládá do extension, takže
nedochází ke ztrátě ani k náhradě jiným zdrojem.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

DEFAULT_ANCHOR = date(2020, 1, 6)
DEFAULT_TZ = "Europe/Prague"

_OFFSET_RE = re.compile(
    r"^D\s*([+-])\s*(\d+)"
    r"(?:\s*[T ]\s*(\d{1,2}):(\d{2})(?::(\d{2}))?)?$",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class OffsetDateTime:
    days: int
    time: time
    has_time: bool
    raw: str


def parse_offset(value: str | None) -> OffsetDateTime:
    if value is None:
        raise ValueError("prázdná hodnota")
    raw = value.strip()
    match = _OFFSET_RE.match(raw)
    if not match:
        raise ValueError(f"neočekávaný relativní čas: {value!r}")

    sign, days_raw, hh, mm, ss = match.groups()
    days = int(days_raw) * (1 if sign == "+" else -1)
    if hh is None:
        return OffsetDateTime(days=days, time=time(0, 0), has_time=False, raw=raw)

    return OffsetDateTime(
        days=days,
        time=time(int(hh), int(mm), int(ss or 0)),
        has_time=True,
        raw=raw,
    )


def parse_anchor(value: str | None) -> date:
    if not value:
        raise ValueError("anchor nesmí být prázdný")
    return date.fromisoformat(value)


def get_timezone(name: str = DEFAULT_TZ) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except Exception:
        return timezone(timedelta(hours=1))  # type: ignore[return-value]


def to_datetime(
    value: str | None,
    anchor: date = DEFAULT_ANCHOR,
    tz: ZoneInfo | None = None,
) -> datetime | None:
    if value is None or not str(value).strip():
        return None
    parsed = parse_offset(value)
    zone = tz or get_timezone()
    return datetime.combine(anchor + timedelta(days=parsed.days), parsed.time, tzinfo=zone)


def format_fhir_datetime(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def to_fhir_datetime(
    value: str | None,
    anchor: date = DEFAULT_ANCHOR,
    tz: ZoneInfo | None = None,
) -> str | None:
    parsed = to_datetime(value, anchor=anchor, tz=tz)
    return format_fhir_datetime(parsed) if parsed else None
