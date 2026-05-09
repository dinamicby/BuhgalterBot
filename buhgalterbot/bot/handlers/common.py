from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from buhgalterbot.bot.keyboards import admin as admin_kb
from buhgalterbot.bot.keyboards import user as user_kb
from buhgalterbot.core.repos.user_company import UserCompanyRepo
from buhgalterbot.core.repos.users import UsersRepo

router = Router(name="common")


@router.message(Command("cancel"))
@router.message(F.text == user_kb.BTN_CANCEL)
async def on_cancel(
    message: Message, state: FSMContext, session: AsyncSession, is_admin: bool
) -> None:
    await state.clear()
    if is_admin:
        await message.answer("Отменено.", reply_markup=admin_kb.main_menu())
        return
    if message.from_user is None:
        return
    u = await UsersRepo(session).get_by_tg(message.from_user.id)
    if u is None:
        await message.answer("Отменено. Используйте /start.")
        return
    cos = list(await UserCompanyRepo(session).companies_for_user(u.id))
    active = cos[0] if cos else None
    await message.answer(
        "Отменено.",
        reply_markup=user_kb.main_menu(
            active_company=active, multi_company=len(cos) > 1
        ),
    )


@router.message(Command("admin"))
async def on_admin_command(
    message: Message, state: FSMContext, is_admin: bool
) -> None:
    if not is_admin:
        await message.answer("Команда доступна только админу.")
        return
    await state.clear()
    await message.answer("Админ-режим включён.", reply_markup=admin_kb.main_menu())


@router.message(F.text == admin_kb.BTN_BACK_TO_USER)
async def on_admin_to_user(
    message: Message, state: FSMContext, is_admin: bool
) -> None:
    if not is_admin:
        return
    await state.clear()
    await message.answer("Пользовательский режим.", reply_markup=user_kb.main_menu())


@router.message(F.text == user_kb.BTN_HELP)
async def on_help(message: Message) -> None:
    await message.answer(
        "Я собираю первичные документы за месяц.\n"
        "📋 Чек-лист — что не хватает за период.\n"
        "📁 Мои документы — что уже загружено.\n"
        "Чтобы загрузить — просто отправьте мне файл (PDF, фото, XML, docx, xlsx).\n"
        "Команды: /start /cancel"
    )


@router.message(F.text == user_kb.BTN_CHECKLIST)
async def on_checklist_stub(message: Message) -> None:
    await message.answer(
        "📋 Чек-лист пока не реализован — появится в следующей итерации (M3)."
    )


@router.message(F.text == admin_kb.BTN_REMINDERS)
async def on_reminders_stub(message: Message, is_admin: bool) -> None:
    if not is_admin:
        return
    await message.answer(
        "🔔 Напоминания пока не реализованы — появятся в следующей итерации (M3)."
    )


@router.message(F.text == admin_kb.BTN_EXPORT)
async def on_export_stub(message: Message, is_admin: bool) -> None:
    if not is_admin:
        return
    await message.answer(
        "📤 Экспорт пока не реализован — появится в следующей итерации (M4)."
    )


@router.message(F.text == admin_kb.BTN_SETTINGS)
async def on_settings_stub(message: Message, is_admin: bool) -> None:
    if not is_admin:
        return
    await message.answer(
        "⚙️ Настройки пока не реализованы — появятся в финальной итерации (M5)."
    )
