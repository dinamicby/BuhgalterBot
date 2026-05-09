from __future__ import annotations

from aiogram import F, Router
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy.ext.asyncio import AsyncSession

from buhgalterbot.bot.keyboards import admin as admin_kb
from buhgalterbot.bot.keyboards import user as user_kb
from buhgalterbot.core.repos.user_company import UserCompanyRepo
from buhgalterbot.core.repos.users import UsersRepo
from buhgalterbot.core.services.active_company import ActiveCompanyService

router = Router(name="company_switch")


@router.message(F.text.startswith("🏢") & (F.text != admin_kb.BTN_COMPANIES))
async def on_switch(
    message: Message,
    session: AsyncSession,
    active_company_svc: ActiveCompanyService,
    is_admin: bool,
) -> None:
    # extra defense: if we're somehow called for an admin in admin mode, skip
    if is_admin:
        return
    if message.from_user is None:
        return
    u = await UsersRepo(session).get_by_tg(message.from_user.id)
    if u is None:
        return
    cos = list(await UserCompanyRepo(session).companies_for_user(u.id))
    if len(cos) <= 1:
        active = cos[0] if cos else None
        await message.answer(
            f"Активная компания: {active.name if active else 'нет'}",
            reply_markup=user_kb.main_menu(active_company=active, multi_company=False),
        )
        return
    active_id = await active_company_svc.get(message.from_user.id)
    rows = [
        [
            InlineKeyboardButton(
                text=f"{'● ' if c.id == active_id else '○ '}{c.name}",
                callback_data=f"co:set:{c.id}",
            )
        ]
        for c in cos
    ]
    await message.answer(
        "Выберите активную компанию:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@router.callback_query(F.data.startswith("co:set:"))
async def cb_set(
    cq: CallbackQuery,
    session: AsyncSession,
    active_company_svc: ActiveCompanyService,
) -> None:
    if cq.from_user is None or cq.message is None or cq.data is None:
        return
    if not isinstance(cq.message, Message):
        return
    company_id = int(cq.data.split(":")[-1])
    u = await UsersRepo(session).get_by_tg(cq.from_user.id)
    if u is None:
        await cq.answer("Не зарегистрированы.", show_alert=True)
        return
    cos = list(await UserCompanyRepo(session).companies_for_user(u.id))
    if not any(c.id == company_id for c in cos):
        await cq.answer("Нет доступа к этой компании.", show_alert=True)
        return
    await active_company_svc.set(cq.from_user.id, company_id)
    active = next(c for c in cos if c.id == company_id)
    await cq.message.edit_text(f"✓ Активная компания: {active.name}")
    await cq.message.answer(
        "Меню обновлено.",
        reply_markup=user_kb.main_menu(
            active_company=active, multi_company=len(cos) > 1
        ),
    )
    await cq.answer()
