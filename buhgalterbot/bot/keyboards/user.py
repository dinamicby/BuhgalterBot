from __future__ import annotations

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from buhgalterbot.core.models import Company

BTN_CHECKLIST = "📋 Чек-лист"
BTN_DOCS = "📁 Мои документы"
BTN_HELP = "❓ Помощь"
BTN_CANCEL = "❌ Отмена"


def main_menu(
    active_company: Company | None = None, multi_company: bool = False
) -> ReplyKeyboardMarkup:
    rows: list[list[KeyboardButton]] = [
        [KeyboardButton(text=BTN_CHECKLIST), KeyboardButton(text=BTN_DOCS)],
    ]
    if active_company is not None and multi_company:
        rows.append([KeyboardButton(text=f"🏢 Компания: {active_company.name}")])
    elif active_company is not None:
        rows.append([KeyboardButton(text=f"🏢 {active_company.name}")])
    rows.append([KeyboardButton(text=BTN_HELP)])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def cancel_only() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=BTN_CANCEL)]],
        resize_keyboard=True,
        one_time_keyboard=False,
    )
