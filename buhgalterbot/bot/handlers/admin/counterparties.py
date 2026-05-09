from __future__ import annotations

import re

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from buhgalterbot.bot.fsm import AdminAddCounterparty
from buhgalterbot.bot.keyboards import inline as inline_kb
from buhgalterbot.core.repos.counterparties import CounterpartiesRepo

router = Router(name="admin.counterparties")
RE_UNP = re.compile(r"^\d{9}$")


@router.callback_query(F.data.startswith("admin:cp:list:"))
async def cb_list(
    cq: CallbackQuery, session: AsyncSession, is_admin: bool
) -> None:
    if not is_admin or cq.message is None or cq.data is None:
        return
    if not isinstance(cq.message, Message):
        return
    company_id = int(cq.data.split(":")[-1])
    items = list(await CounterpartiesRepo(session).list_active(company_id))
    title = f"Контрагенты ({len(items)}):" if items else "Контрагентов нет."
    await cq.message.edit_text(
        title, reply_markup=inline_kb.counterparties_list(items, company_id)
    )
    await cq.answer()


@router.callback_query(F.data.startswith("admin:cp:add:"))
async def cb_add(
    cq: CallbackQuery, state: FSMContext, is_admin: bool
) -> None:
    if not is_admin or cq.message is None or cq.data is None:
        return
    if not isinstance(cq.message, Message):
        return
    company_id = int(cq.data.split(":")[-1])
    await state.update_data(company_id=company_id)
    await state.set_state(AdminAddCounterparty.unp)
    await cq.message.answer("Введите УНП (9 цифр):")
    await cq.answer()


@router.message(StateFilter(AdminAddCounterparty.unp))
async def on_unp(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    unp = (message.text or "").strip()
    if not RE_UNP.match(unp):
        await message.answer("УНП должен быть ровно 9 цифр. Ещё раз:")
        return
    data = await state.get_data()
    if await CounterpartiesRepo(session).find_by_unp(data["company_id"], unp):
        await message.answer("Контрагент с таким УНП уже есть. Введите другой или /cancel:")
        return
    await state.update_data(unp=unp)
    await state.set_state(AdminAddCounterparty.name)
    await message.answer("Введите название (например: ИП Иванов И.И.):")


@router.message(StateFilter(AdminAddCounterparty.name))
async def on_name(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer("Слишком короткое. Ещё раз:")
        return
    data = await state.get_data()
    cp = await CounterpartiesRepo(session).add(
        company_id=data["company_id"], unp=data["unp"], name=name,
    )
    await state.clear()
    await message.answer(f"✓ Создан: {cp.name} ({cp.unp})")


@router.callback_query(F.data.startswith("admin:cp:open:"))
async def cb_open(
    cq: CallbackQuery, session: AsyncSession, is_admin: bool
) -> None:
    if not is_admin or cq.message is None or cq.data is None:
        return
    if not isinstance(cq.message, Message):
        return
    cp = await CounterpartiesRepo(session).get(int(cq.data.split(":")[-1]))
    if cp is None or cp.archived_at is not None:
        await cq.answer("Не найдено.", show_alert=True)
        return
    await cq.message.edit_text(
        f"🤝 <b>{cp.name}</b>\nУНП: <code>{cp.unp}</code>",
        reply_markup=inline_kb.counterparty_card(cp),
    )
    await cq.answer()


@router.callback_query(F.data.startswith("admin:cp:archive:"))
async def cb_archive(
    cq: CallbackQuery, session: AsyncSession, is_admin: bool
) -> None:
    if not is_admin or cq.message is None or cq.data is None:
        return
    if not isinstance(cq.message, Message):
        return
    repo = CounterpartiesRepo(session)
    cp = await repo.get(int(cq.data.split(":")[-1]))
    if cp is None:
        await cq.answer("Не найдено.", show_alert=True)
        return
    company_id = cp.company_id
    await repo.archive(cp)
    items = list(await repo.list_active(company_id))
    await cq.message.edit_text(
        f"✓ Архивирован.\n\nКонтрагенты ({len(items)}):",
        reply_markup=inline_kb.counterparties_list(items, company_id),
    )
    await cq.answer()
