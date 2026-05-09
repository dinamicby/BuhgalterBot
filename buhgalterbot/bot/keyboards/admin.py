from __future__ import annotations

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

BTN_COMPANIES = "🏢 Компании"
BTN_USERS = "👥 Пользователи"
BTN_EXPORT = "📤 Экспорт"
BTN_REMINDERS = "🔔 Напоминания"
BTN_SETTINGS = "⚙️ Настройки"
BTN_BACK_TO_USER = "⬅ В пользовательский режим"


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_COMPANIES), KeyboardButton(text=BTN_USERS)],
            [KeyboardButton(text=BTN_EXPORT), KeyboardButton(text=BTN_REMINDERS)],
            [KeyboardButton(text=BTN_SETTINGS)],
            [KeyboardButton(text=BTN_BACK_TO_USER)],
        ],
        resize_keyboard=True,
    )
