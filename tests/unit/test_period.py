from datetime import date

import pytest

from buhgalterbot.core.services.period import (
    format_period,
    next_month,
    parse_period,
    period_label_ru,
    previous_month,
)


def test_parse_period_iso():
    assert parse_period("2026-04") == date(2026, 4, 1)
    assert parse_period("2026-04-15") == date(2026, 4, 1)


def test_parse_period_invalid():
    with pytest.raises(ValueError):
        parse_period("nonsense")
    with pytest.raises(ValueError):
        parse_period("2026-13")


def test_format_period():
    assert format_period(date(2026, 4, 1)) == "2026-04"


def test_previous_month_normal():
    assert previous_month(date(2026, 4, 1)) == date(2026, 3, 1)


def test_previous_month_january_rolls_over():
    assert previous_month(date(2026, 1, 1)) == date(2025, 12, 1)


def test_next_month_december_rolls_over():
    assert next_month(date(2026, 12, 1)) == date(2027, 1, 1)


def test_period_label_ru():
    assert period_label_ru(date(2026, 4, 1)) == "Апрель 2026"
    assert period_label_ru(date(2026, 1, 1)) == "Январь 2026"
