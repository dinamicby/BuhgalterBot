from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from buhgalterbot.core.models import Company, Counterparty

# Inline-клавиатуры наполняются по мере добавления handler'ов.
# Соглашение по callback_data: префикс 'мнемоника:аргументы' через ':'.
# Например: 'admin:co:edit:42', 'upload:period:2026-04', 'doc:view:123'.


def companies_list(companies: list[Company]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=c.name, callback_data=f"admin:co:open:{c.id}")]
        for c in companies
    ]
    rows.append([InlineKeyboardButton(text="➕ Добавить компанию", callback_data="admin:co:add")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def company_card(company: Company) -> InlineKeyboardMarkup:
    cid = company.id
    rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="📋 Шаблоны чек-листа", callback_data=f"admin:tpl:list:{cid}")],
        [InlineKeyboardButton(text="🤝 Контрагенты", callback_data=f"admin:cp:list:{cid}")],
        [
            InlineKeyboardButton(
                text="👥 Пользователи компании",
                callback_data=f"admin:co:users:{cid}",
            )
        ],
        [InlineKeyboardButton(text="⏰ Расписание напоминаний", callback_data=f"admin:rem:{cid}")],
        [InlineKeyboardButton(text="📤 Экспорт за месяц", callback_data=f"admin:exp:co:{cid}")],
        [
            InlineKeyboardButton(text="✏️ Изменить", callback_data=f"admin:co:edit:{cid}"),
            InlineKeyboardButton(text="🗑 Удалить", callback_data=f"admin:co:delete:{cid}"),
        ],
        [InlineKeyboardButton(text="⬅ Назад", callback_data="admin:co:list")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def counterparties_list(
    items: list[Counterparty], company_id: int
) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=f"{c.name} ({c.unp})",
                              callback_data=f"admin:cp:open:{c.id}")]
        for c in items
    ]
    rows.append([
        InlineKeyboardButton(text="➕ Новый", callback_data=f"admin:cp:add:{company_id}")
    ])
    rows.append([
        InlineKeyboardButton(text="⬅ Назад", callback_data=f"admin:co:open:{company_id}")
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def counterparty_card(cp: Counterparty) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🗑 Архивировать",
                              callback_data=f"admin:cp:archive:{cp.id}")],
        [InlineKeyboardButton(text="⬅ К списку",
                              callback_data=f"admin:cp:list:{cp.company_id}")],
    ])


def confirm_yes_no(yes_data: str, no_data: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✓ Подтвердить", callback_data=yes_data),
                InlineKeyboardButton(text="❌ Отмена", callback_data=no_data),
            ]
        ]
    )
