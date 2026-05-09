from __future__ import annotations

import calendar
import re
from datetime import date

_RE_ISO = re.compile(r"^(\d{4})-(\d{1,2})(?:-\d{1,2})?$")

_MONTHS_RU = [
    "Январь",
    "Февраль",
    "Март",
    "Апрель",
    "Май",
    "Июнь",
    "Июль",
    "Август",
    "Сентябрь",
    "Октябрь",
    "Ноябрь",
    "Декабрь",
]


def parse_period(value: str) -> date:
    m = _RE_ISO.match(value.strip())
    if not m:
        raise ValueError(f"Bad period: {value!r}")
    year = int(m.group(1))
    month = int(m.group(2))
    if not (1 <= month <= 12):
        raise ValueError(f"Bad month in period: {value!r}")
    return date(year, month, 1)


def format_period(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def previous_month(d: date) -> date:
    if d.month == 1:
        return date(d.year - 1, 12, 1)
    return date(d.year, d.month - 1, 1)


def next_month(d: date) -> date:
    if d.month == 12:
        return date(d.year + 1, 1, 1)
    return date(d.year, d.month + 1, 1)


def period_label_ru(d: date) -> str:
    return f"{_MONTHS_RU[d.month - 1]} {d.year}"


def days_in_period(d: date) -> int:
    return calendar.monthrange(d.year, d.month)[1]
