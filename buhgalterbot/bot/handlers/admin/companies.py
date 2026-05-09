from __future__ import annotations

import re

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from buhgalterbot.bot.fsm import AdminAddCompany, AdminEditCompany
from buhgalterbot.bot.keyboards import admin as admin_kb
from buhgalterbot.bot.keyboards import inline as inline_kb
from buhgalterbot.core.repos.companies import CompaniesRepo

router = Router(name="admin.companies")
RE_UNP = re.compile(r"^\d{9}$")
RE_SLUG = re.compile(r"^[a-z][a-z0-9_-]{1,30}$")

_CYR_TO_LAT = str.maketrans({
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh", "з": "z",
    "и": "i", "й": "i", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
    "с": "s", "т": "t", "у": "u", "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh",
    "щ": "sh", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya", " ": "_",
})


def _slugify(name: str) -> str:
    s = name.lower().translate(_CYR_TO_LAT)
    s = re.sub(r"[^a-z0-9_-]", "", s)
    s = re.sub(r"_+", "_", s).strip("_-")
    return s[:30] or "company"


@router.message(F.text == admin_kb.BTN_COMPANIES)
async def on_companies(message: Message, session: AsyncSession, is_admin: bool) -> None:
    if not is_admin:
        return
    repo = CompaniesRepo(session)
    items = list(await repo.list_all())
    title = f"Компании ({len(items)}):" if items else "Компаний пока нет."
    await message.answer(title, reply_markup=inline_kb.companies_list(items))


@router.callback_query(F.data == "admin:co:list")
async def cb_list(cq: CallbackQuery, session: AsyncSession, is_admin: bool) -> None:
    if not is_admin or not isinstance(cq.message, Message):
        return
    items = list(await CompaniesRepo(session).list_all())
    await cq.message.edit_text(
        f"Компании ({len(items)}):", reply_markup=inline_kb.companies_list(items)
    )
    await cq.answer()


@router.callback_query(F.data == "admin:co:add")
async def cb_add(cq: CallbackQuery, state: FSMContext, is_admin: bool) -> None:
    if not is_admin or not isinstance(cq.message, Message):
        return
    await state.set_state(AdminAddCompany.name)
    await cq.message.answer("Введите название компании (например: ООО Ромашка):")
    await cq.answer()


@router.message(StateFilter(AdminAddCompany.name))
async def on_name(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer("Слишком короткое название. Введите ещё раз:")
        return
    suggested = _slugify(name)
    repo = CompaniesRepo(session)
    if await repo.get_by_slug(suggested):
        suggested = f"{suggested}_2"
    await state.update_data(name=name, slug=suggested)
    await state.set_state(AdminAddCompany.slug)
    await message.answer(
        f"Slug (для путей на Я.Диске): <code>{suggested}</code>\n"
        "Отправьте свой вариант или /next для предложенного:"
    )


@router.message(StateFilter(AdminAddCompany.slug))
async def on_slug(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    text = (message.text or "").strip()
    data = await state.get_data()
    slug = data["slug"] if text == "/next" else text.lower()
    if not RE_SLUG.match(slug):
        await message.answer("Slug должен быть [a-z0-9_-]{2,30}, начинаться с буквы. Ещё раз:")
        return
    if await CompaniesRepo(session).get_by_slug(slug):
        await message.answer("Такой slug занят. Выберите другой:")
        return
    await state.update_data(slug=slug)
    await state.set_state(AdminAddCompany.unp)
    await message.answer("Введите УНП компании (9 цифр):")


@router.message(StateFilter(AdminAddCompany.unp))
async def on_unp(message: Message, state: FSMContext) -> None:
    unp = (message.text or "").strip()
    if not RE_UNP.match(unp):
        await message.answer("УНП должен быть ровно 9 цифр. Ещё раз:")
        return
    data = await state.get_data()
    await state.update_data(unp=unp)
    await state.set_state(AdminAddCompany.confirm)
    await message.answer(
        f"Создать компанию?\n"
        f"Название: <b>{data['name']}</b>\n"
        f"Slug: <code>{data['slug']}</code>\n"
        f"УНП: <code>{unp}</code>",
        reply_markup=inline_kb.confirm_yes_no("admin:co:create:yes", "admin:co:create:no"),
    )


@router.callback_query(F.data == "admin:co:create:yes", StateFilter(AdminAddCompany.confirm))
async def cb_create_yes(
    cq: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    data = await state.get_data()
    repo = CompaniesRepo(session)
    co = await repo.add(slug=data["slug"], name=data["name"], unp=data["unp"])
    await state.clear()
    if not isinstance(cq.message, Message):
        return
    await cq.message.edit_text(f"✓ Компания создана: {co.name}")
    items = list(await repo.list_all())
    await cq.message.answer(
        f"Компании ({len(items)}):", reply_markup=inline_kb.companies_list(items)
    )
    await cq.answer()


@router.callback_query(F.data == "admin:co:create:no", StateFilter(AdminAddCompany.confirm))
async def cb_create_no(cq: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if not isinstance(cq.message, Message):
        return
    await cq.message.edit_text("Создание отменено.")
    await cq.answer()


@router.callback_query(F.data.startswith("admin:co:open:"))
async def cb_open(
    cq: CallbackQuery, session: AsyncSession, is_admin: bool
) -> None:
    if not is_admin or not isinstance(cq.message, Message) or cq.data is None:
        return
    company_id = int(cq.data.split(":")[-1])
    co = await CompaniesRepo(session).get(company_id)
    if co is None:
        await cq.answer("Компания не найдена.", show_alert=True)
        return
    await cq.message.edit_text(
        f"🏢 <b>{co.name}</b>\nУНП: <code>{co.unp}</code> · slug: <code>{co.slug}</code>",
        reply_markup=inline_kb.company_card(co),
    )
    await cq.answer()


@router.callback_query(F.data.startswith("admin:co:edit:"))
async def cb_edit(
    cq: CallbackQuery, state: FSMContext, session: AsyncSession, is_admin: bool
) -> None:
    if not is_admin or not isinstance(cq.message, Message) or cq.data is None:
        return
    company_id = int(cq.data.split(":")[-1])
    co = await CompaniesRepo(session).get(company_id)
    if not co:
        await cq.answer("Не найдено.", show_alert=True)
        return
    await state.update_data(company_id=co.id, unp=co.unp, name=co.name)
    await state.set_state(AdminEditCompany.name)
    await cq.message.answer(f"Текущее название: {co.name}\nВведите новое или /skip:")
    await cq.answer()


@router.message(StateFilter(AdminEditCompany.name))
async def on_edit_name(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    data = await state.get_data()
    new_name = data["name"] if text == "/skip" else text
    await state.update_data(name=new_name)
    await state.set_state(AdminEditCompany.unp)
    await message.answer(f"Текущий УНП: {data['unp']}\nВведите новый или /skip:")


@router.message(StateFilter(AdminEditCompany.unp))
async def on_edit_unp(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    text = (message.text or "").strip()
    data = await state.get_data()
    new_unp = data["unp"] if text == "/skip" else text
    if not RE_UNP.match(new_unp):
        await message.answer("УНП должен быть ровно 9 цифр. Ещё раз:")
        return
    repo = CompaniesRepo(session)
    co = await repo.get(data["company_id"])
    if co is None:
        await state.clear()
        await message.answer("Компания исчезла.")
        return
    await repo.update(co, name=data["name"], unp=new_unp)
    await state.clear()
    await message.answer(f"✓ Обновлено: {co.name} (УНП {new_unp})")


@router.callback_query(F.data.startswith("admin:co:delete:"))
async def cb_delete(
    cq: CallbackQuery, session: AsyncSession, is_admin: bool
) -> None:
    if not is_admin or not isinstance(cq.message, Message) or cq.data is None:
        return
    company_id = int(cq.data.split(":")[-1])
    repo = CompaniesRepo(session)
    co = await repo.get(company_id)
    if not co:
        await cq.answer("Не найдено.", show_alert=True)
        return
    if await repo.has_documents(company_id):
        await cq.answer(
            "В компании есть документы — удаление запрещено.",
            show_alert=True,
        )
        return
    await repo.delete(co)
    await cq.message.edit_text(f"✓ Компания «{co.name}» удалена.")
    await cq.answer()
