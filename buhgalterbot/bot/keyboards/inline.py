from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from buhgalterbot.core.domain.enums import DocTypeCode
from buhgalterbot.core.models import Company, Counterparty, User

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


def users_list(pending: list[User], active: list[User]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if pending:
        rows.append([
            InlineKeyboardButton(text=f"⏳ Pending ({len(pending)})", callback_data="noop")
        ])
        for u in pending:
            label = u.full_name or f"id:{u.telegram_id}"
            rows.append([
                InlineKeyboardButton(
                    text=f"🔴 {label}",
                    callback_data=f"admin:user:open:{u.id}",
                )
            ])
    if active:
        rows.append([
            InlineKeyboardButton(text=f"✓ Активные ({len(active)})", callback_data="noop")
        ])
        for u in active:
            rows.append([
                InlineKeyboardButton(
                    text=u.full_name or f"id:{u.telegram_id}",
                    callback_data=f"admin:user:open:{u.id}",
                )
            ])
    if not rows:
        rows = [[InlineKeyboardButton(text="Пусто", callback_data="noop")]]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def doc_edit_menu(doc_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Тип", callback_data=f"doc:edit:type:{doc_id}")],
        [InlineKeyboardButton(text="Контрагент УНП", callback_data=f"doc:edit:cp_unp:{doc_id}")],
        [InlineKeyboardButton(
            text="Контрагент название", callback_data=f"doc:edit:cp_name:{doc_id}"
        )],
        [InlineKeyboardButton(text="Номер", callback_data=f"doc:edit:number:{doc_id}")],
        [InlineKeyboardButton(text="Дата YYYY-MM-DD", callback_data=f"doc:edit:date:{doc_id}")],
        [InlineKeyboardButton(text="Сумма / НДС", callback_data=f"doc:edit:total:{doc_id}")],
        [InlineKeyboardButton(text="⬅ Назад", callback_data=f"doc:view:{doc_id}")],
    ])


def doc_type_picker(doc_id: int) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=t.value, callback_data=f"doc:set_type:{doc_id}:{t.value}")]
        for t in DocTypeCode
    ]
    rows.append([InlineKeyboardButton(text="⬅ Назад", callback_data=f"doc:edit:menu:{doc_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def companies_checkbox(
    companies: list[Company],
    selected: set[int],
    user_id: int,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for c in companies:
        mark = "☑" if c.id in selected else "☐"
        rows.append([
            InlineKeyboardButton(
                text=f"{mark} {c.name}",
                callback_data=f"admin:user:link:toggle:{user_id}:{c.id}",
            )
        ])
    rows.append([
        InlineKeyboardButton(
            text="✓ Подтвердить",
            callback_data=f"admin:user:link:save:{user_id}",
        ),
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data=f"admin:user:link:cancel:{user_id}",
        ),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)
