"""Relative time handling (``D+5 05:43:00`` style values from the source XML)."""

from __future__ import annotations

import re
from dataclasses import dataclass

_REL_RE = re.compile(
    r"^\s*D\s*(?P<sign>[+-])\s*(?P<day>\d+)(?:[\sT-]+(?P<hh>\d{1,2}):(?P<mm>\d{2})(?::(?P<ss>\d{2}))?)?\s*$"
)


@dataclass(frozen=True, slots=True, order=True)
class RelTime:
    """A time relative to the day of surgery (D0)."""

    day: int
    minutes: int | None = None  # minutes since midnight, None if unknown

    @property
    def hhmm(self) -> str | None:
        if self.minutes is None:
            return None
        return f"{self.minutes // 60:02d}:{self.minutes % 60:02d}"

    @property
    def sort_key(self) -> tuple[int, int]:
        return (self.day, self.minutes if self.minutes is not None else -1)

    def label(self) -> str:
        """Day label used everywhere in the UI: ``D-3``, ``D0``, ``D+5``."""
        return day_label(self.day)

    def display(self) -> str:
        """``D+5 05:43`` (the format used in prompts and citations)."""
        sign = "+" if self.day >= 0 else "-"
        base = f"D{sign}{abs(self.day)}"
        return f"{base} {self.hhmm}" if self.hhmm else base


def parse_rel(value: str | None) -> RelTime | None:
    """Parse ``D+5 05:43:00``, ``D-3``, ``D+9T10:02:00`` or ``D+6-09:14``; None when unparseable."""
    if not value:
        return None
    m = _REL_RE.match(value)
    if not m:
        return None
    day = int(m.group("day")) * (-1 if m.group("sign") == "-" else 1)
    minutes = None
    if m.group("hh") is not None:
        minutes = int(m.group("hh")) * 60 + int(m.group("mm"))
    return RelTime(day=day, minutes=minutes)


def day_label(day: int) -> str:
    if day == 0:
        return "D0"
    return f"D+{day}" if day > 0 else f"D{day}"


def parse_day_label(label: str) -> int:
    """Inverse of :func:`day_label` (also accepts ``D+0``)."""
    m = re.match(r"^D([+-]?\d+)$", label.strip())
    if not m:
        raise ValueError(f"invalid day label: {label!r}")
    return int(m.group(1))
