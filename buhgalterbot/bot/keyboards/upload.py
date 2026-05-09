from __future__ import annotations

from datetime import date

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from buhgalterbot.core.models import Company
from buhgalterbot.core.services.period import (
    format_period,
    period_label_ru,
    previous_month,
)


def period_picker(current: date, focus: date | None = None) -> InlineKeyboardMarkup:
    f = focus or current
    p1 = previous_month(f)
    p2 = previous_month(p1)
    rows = [
        [InlineKeyboardButton(
            text=(
                f"{period_label_ru(f)} (текущий)" if f == current
                else period_label_ru(f)
            ),
            callback_data=f"upl:period:{format_period(f)}",
        )],
        [
            InlineKeyboardButton(
                text=period_label_ru(p1), callback_data=f"upl:period:{format_period(p1)}"
            ),
            InlineKeyboardButton(
                text=period_label_ru(p2), callback_data=f"upl:period:{format_period(p2)}"
            ),
        ],
        [InlineKeyboardButton(
            text="📅 Другой месяц", callback_data=f"upl:nav:{format_period(f)}"
        )],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="upl:cancel")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def period_navigator(focus: date) -> InlineKeyboardMarkup:
    months_rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    months = [
        "Янв", "Фев", "Мар", "Апр", "Май", "Июн",
        "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек",
    ]
    for m in range(1, 13):
        d = date(focus.year, m, 1)
        row.append(InlineKeyboardButton(
            text=months[m - 1],
            callback_data=f"upl:period:{format_period(d)}",
        ))
        if len(row) == 4:
            months_rows.append(row)
            row = []

    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=f"⬅ {focus.year - 1}",
                callback_data=f"upl:nav:{format_period(date(focus.year - 1, focus.month, 1))}",
            ),
            InlineKeyboardButton(text=str(focus.year), callback_data="noop"),
            InlineKeyboardButton(
                text=f"{focus.year + 1} ➡",
                callback_data=f"upl:nav:{format_period(date(focus.year + 1, focus.month, 1))}",
            ),
        ],
        *months_rows,
        [InlineKeyboardButton(text="❌ Отмена", callback_data="upl:cancel")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def companies_picker(companies: list[Company]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=c.name, callback_data=f"upl:co:{c.id}")]
        for c in companies
    ]
    rows.append([InlineKeyboardButton(text="❌ Отмена", callback_data="upl:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def duplicate_prompt() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Это другой документ — добавить", callback_data="upl:dup:keep")],
        [InlineKeyboardButton(text="Перезалить (заменить)", callback_data="upl:dup:replace")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="upl:cancel")],
    ])
