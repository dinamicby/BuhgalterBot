from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from buhgalterbot.bot.keyboards import admin as admin_kb
from buhgalterbot.bot.keyboards import inline as inline_kb
from buhgalterbot.core.domain.enums import UserStatus
from buhgalterbot.core.repos.companies import CompaniesRepo
from buhgalterbot.core.repos.user_company import UserCompanyRepo
from buhgalterbot.core.repos.users import UsersRepo

router = Router(name="admin.users")
log = structlog.get_logger("bot.admin.users")


@router.message(F.text == admin_kb.BTN_USERS)
async def on_users(
    message: Message, session: AsyncSession, is_admin: bool
) -> None:
    if not is_admin:
        return
    users = UsersRepo(session)
    pending = list(await users.list_pending())
    active = list(await users.list_active())
    await message.answer(
        f"Pending: {len(pending)} · активных: {len(active)}",
        reply_markup=inline_kb.users_list(pending, active),
    )


@router.callback_query(F.data.startswith("admin:user:open:"))
async def cb_open(
    cq: CallbackQuery, session: AsyncSession, is_admin: bool
) -> None:
    if not is_admin or cq.message is None or cq.data is None:
        return
    if not isinstance(cq.message, Message):
        return
    user_id = int(cq.data.split(":")[-1])
    u = await UsersRepo(session).get_by_id(user_id)
    if u is None:
        await cq.answer("Не найден.", show_alert=True)
        return
    cos = list(await CompaniesRepo(session).list_all())
    linked = await UserCompanyRepo(session).companies_for_user(u.id)
    linked_ids = {c.id for c in linked}
    await cq.message.edit_text(
        f"👤 <b>{u.full_name or u.telegram_id}</b>\n"
        f"TG: <code>{u.telegram_id}</code>\nСтатус: {u.status}\n\n"
        "Выберите компании для привязки:",
        reply_markup=inline_kb.companies_checkbox(cos, linked_ids, u.id),
    )
    await cq.answer()


@router.callback_query(F.data.startswith("admin:user:link:toggle:"))
async def cb_toggle(
    cq: CallbackQuery, session: AsyncSession, is_admin: bool
) -> None:
    if not is_admin or cq.message is None or cq.data is None:
        return
    if not isinstance(cq.message, Message):
        return
    parts = cq.data.split(":")
    user_id = int(parts[4])
    company_id = int(parts[5])
    uc = UserCompanyRepo(session)
    linked = {c.id for c in await uc.companies_for_user(user_id)}
    if company_id in linked:
        await uc.unlink(user_id, company_id)
        linked.discard(company_id)
    else:
        await uc.link(user_id, company_id)
        linked.add(company_id)
    cos = list(await CompaniesRepo(session).list_all())
    await cq.message.edit_reply_markup(
        reply_markup=inline_kb.companies_checkbox(cos, linked, user_id)
    )
    await cq.answer("Сохранено.")


@router.callback_query(F.data.startswith("admin:user:link:save:"))
async def cb_save(
    cq: CallbackQuery, session: AsyncSession, is_admin: bool, bot: Bot
) -> None:
    if not is_admin or cq.message is None or cq.data is None:
        return
    if not isinstance(cq.message, Message):
        return
    user_id = int(cq.data.split(":")[-1])
    u = await UsersRepo(session).get_by_id(user_id)
    if u is None:
        await cq.answer("Не найден.", show_alert=True)
        return
    linked = list(await UserCompanyRepo(session).companies_for_user(u.id))
    if not linked:
        await cq.answer(
            "Сначала выберите хотя бы одну компанию.",
            show_alert=True,
        )
        return
    if u.status == UserStatus.PENDING.value:
        await UsersRepo(session).set_status(u, UserStatus.ACTIVE)
    text_linked = ", ".join(c.name for c in linked) if linked else "(нет)"
    await cq.message.edit_text(
        f"✓ {u.full_name or u.telegram_id} привязан к: {text_linked}"
    )
    try:
        await bot.send_message(
            u.telegram_id,
            "Доступ выдан. Используйте /start для начала.",
        )
    except Exception:
        log.warning("notify.user.failed", tg_id=u.telegram_id)
    await cq.answer()


@router.callback_query(F.data.startswith("admin:user:link:cancel:"))
async def cb_link_cancel(cq: CallbackQuery) -> None:
    if cq.message is None or not isinstance(cq.message, Message):
        return
    await cq.message.edit_text("Отменено.")
    await cq.answer()


@router.callback_query(F.data == "noop")
async def cb_noop(cq: CallbackQuery) -> None:
    await cq.answer()
