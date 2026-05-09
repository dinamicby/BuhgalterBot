from __future__ import annotations

import structlog
from aiogram import Bot, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from buhgalterbot.bot.keyboards import admin as admin_kb
from buhgalterbot.bot.keyboards import user as user_kb
from buhgalterbot.config import Settings
from buhgalterbot.core.domain.enums import UserStatus
from buhgalterbot.core.repos.user_company import UserCompanyRepo
from buhgalterbot.core.repos.users import UsersRepo

router = Router(name="start")
log = structlog.get_logger("bot.start")


@router.message(CommandStart())
async def on_start(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    is_admin: bool,
    bot: Bot,
    settings: Settings,
) -> None:
    await state.clear()
    assert message.from_user is not None

    users = UsersRepo(session)
    user, created = await users.get_or_create_by_tg(
        telegram_id=message.from_user.id,
        full_name=message.from_user.full_name,
    )

    if is_admin and user.status != UserStatus.ACTIVE.value:
        await users.set_status(user, UserStatus.ACTIVE)

    if user.status == UserStatus.PENDING.value and created:
        await _notify_admins(bot, settings, message.from_user.id, message.from_user.full_name)

    if user.status == UserStatus.PENDING.value:
        await message.answer(
            "Привет! Доступ ожидает подтверждения админа.\n"
            f"Ваш ID: <code>{message.from_user.id}</code>"
        )
        return

    if is_admin:
        await message.answer(
            "👋 Привет, админ. Используйте меню ниже.",
            reply_markup=admin_kb.main_menu(),
        )
        return

    uc = UserCompanyRepo(session)
    companies = list(await uc.companies_for_user(user.id))
    if not companies:
        await message.answer("Доступ выдан, но компании ещё не привязаны. Ожидайте.")
        return
    active = companies[0]
    await message.answer(
        f"Привет, {message.from_user.first_name}! Активная компания: {active.name}.",
        reply_markup=user_kb.main_menu(
            active_company=active, multi_company=len(companies) > 1
        ),
    )


async def _notify_admins(
    bot: Bot, settings: Settings, tg_id: int, full_name: str,
) -> None:
    text = (
        f"🆕 Запрос доступа\nID: <code>{tg_id}</code>\nИмя: {full_name}\n\n"
        "Откройте /admin → 👥 Пользователи, чтобы привязать."
    )
    for admin_id in settings.admin_tg_ids:
        try:
            await bot.send_message(admin_id, text)
        except Exception:
            log.warning("admin.notify_failed", admin_id=admin_id)
