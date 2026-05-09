from __future__ import annotations

from datetime import date as _date
from decimal import Decimal, InvalidOperation

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy import select
from sqlalchemy import text as sql_text
from sqlalchemy.ext.asyncio import AsyncSession

from buhgalterbot.bot.fsm import Upload
from buhgalterbot.bot.keyboards import inline as inline_kb
from buhgalterbot.bot.keyboards import user as user_kb
from buhgalterbot.bot.views import render_document_card
from buhgalterbot.core.models import DocumentType
from buhgalterbot.core.repos.companies import CompaniesRepo
from buhgalterbot.core.repos.documents import DocumentsRepo
from buhgalterbot.core.repos.user_company import UserCompanyRepo
from buhgalterbot.core.repos.users import UsersRepo
from buhgalterbot.core.services.active_company import ActiveCompanyService
from buhgalterbot.core.services.period import (
    format_period,
    next_month,
    parse_period,
    period_label_ru,
    previous_month,
)
from buhgalterbot.core.services.yadisk import YadiskService

router = Router(name="documents")
log = structlog.get_logger("bot.documents")


@router.message(F.text == user_kb.BTN_DOCS)
async def on_my_docs(
    message: Message,
    session: AsyncSession,
    active_company_svc: ActiveCompanyService,
) -> None:
    if message.from_user is None:
        return
    user = await UsersRepo(session).get_by_tg(message.from_user.id)
    if user is None or user.status != "active":
        await message.answer("Используйте /start.")
        return
    cos = list(await UserCompanyRepo(session).companies_for_user(user.id))
    if not cos:
        await message.answer("Не привязаны к компаниям. Свяжитесь с админом.")
        return
    active_id = await active_company_svc.get(message.from_user.id) or cos[0].id
    active = next((c for c in cos if c.id == active_id), cos[0])
    period = _date.today().replace(day=1)
    await _render_docs_list(message, session, active.name, active.id, period)


async def _render_docs_list(
    target: Message | CallbackQuery,
    session: AsyncSession,
    company_name: str,
    company_id: int,
    period: _date,
) -> None:
    docs = list(await DocumentsRepo(session).list_for_period(company_id, period))
    title = f"📁 {company_name} — {period_label_ru(period)} ({len(docs)} файлов)"
    if not docs:
        title += "\n\nЗа этот период документов нет."
    else:
        lines = [title, ""]
        for d in docs[:20]:  # cap at 20 per page; pagination — Phase 2
            ts = d.uploaded_at.strftime("%d.%m %H:%M")
            lines.append(f"#{d.id} {d.original_filename} · {ts}")
        if len(docs) > 20:
            lines.append(f"\n…и ещё {len(docs) - 20} (пагинация — позже)")
        title = "\n".join(lines)
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=f"⬅ {period_label_ru(previous_month(period))}",
                callback_data=f"mydocs:p:{company_id}:{format_period(previous_month(period))}",
            ),
            InlineKeyboardButton(
                text=f"{period_label_ru(next_month(period))} ➡",
                callback_data=f"mydocs:p:{company_id}:{format_period(next_month(period))}",
            ),
        ],
    ]
    # If docs exist, add per-doc inline buttons (1 row each, view + delete)
    for d in docs[:10]:
        rows.append([
            InlineKeyboardButton(text=f"👁 #{d.id}", callback_data=f"doc:view:{d.id}"),
            InlineKeyboardButton(text=f"🗑 #{d.id}", callback_data=f"doc:del:{d.id}"),
        ])
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    msg = target if isinstance(target, Message) else target.message
    if msg is None:
        return
    if hasattr(msg, "edit_text"):
        try:
            await msg.edit_text(title, reply_markup=kb)
            return
        except Exception:
            log.debug("docs_list.edit_failed_fallback_to_answer")
    await msg.answer(title, reply_markup=kb)


@router.callback_query(F.data.startswith("mydocs:p:"))
async def cb_mydocs_period(cq: CallbackQuery, session: AsyncSession) -> None:
    if cq.message is None or not isinstance(cq.message, Message) or cq.data is None:
        return
    parts = cq.data.split(":")
    company_id = int(parts[2])
    period = parse_period(parts[3])
    co = await CompaniesRepo(session).get(company_id)
    if co is None:
        await cq.answer("Компания пропала.", show_alert=True)
        return
    await _render_docs_list(cq, session, co.name, company_id, period)
    await cq.answer()


@router.callback_query(F.data.startswith("doc:view:"))
async def cb_view(
    cq: CallbackQuery, session: AsyncSession,
) -> None:
    if cq.message is None or not isinstance(cq.message, Message) or cq.data is None:
        return
    doc_id = int(cq.data.split(":")[-1])
    d = await DocumentsRepo(session).get_active(doc_id)
    if d is None:
        await cq.answer("Документ не найден.", show_alert=True)
        return
    text, kb = render_document_card(d)
    await cq.message.edit_text(text, reply_markup=kb)
    await cq.answer()


@router.callback_query(F.data.startswith("doc:dl:"))
async def cb_download(
    cq: CallbackQuery,
    session: AsyncSession,
    bot: Bot,
    yadisk: YadiskService,
) -> None:
    if cq.from_user is None or cq.data is None:
        return
    doc_id = int(cq.data.split(":")[-1])
    d = await DocumentsRepo(session).get_active(doc_id)
    if d is None:
        await cq.answer("Не найден.", show_alert=True)
        return
    if d.size_bytes <= 20 * 1024 * 1024 and d.tg_file_id:
        try:
            await bot.send_document(cq.from_user.id, d.tg_file_id)
            await cq.answer()
            return
        except Exception:
            log.warning("doc.send_via_tg_file_id_failed", doc_id=doc_id)
    # Fallback via Y.Disk public link (PublishedLinksService comes in M4 — for now,
    # do a direct publish/unpublish through the YadiskService).
    try:
        url = await yadisk.publish(d.yadisk_path)
        await bot.send_message(
            cq.from_user.id, f"Ссылка на файл: {url}\n(удалится автоматически)",
        )
    except Exception:
        log.exception("doc.publish_failed", doc_id=doc_id)
        await cq.answer("Не удалось получить ссылку.", show_alert=True)
        return
    await cq.answer()


@router.callback_query(F.data.startswith("doc:del:"))
async def cb_delete(cq: CallbackQuery, session: AsyncSession) -> None:
    if cq.message is None or not isinstance(cq.message, Message) or cq.data is None:
        return
    doc_id = int(cq.data.split(":")[-1])
    repo = DocumentsRepo(session)
    d = await repo.get_active(doc_id)
    if d is None:
        await cq.answer("Не найден.", show_alert=True)
        return
    if d.matched_checklist_item_id:
        await session.execute(
            sql_text(
                "UPDATE checklist_items "
                "SET fulfilled_count = GREATEST(fulfilled_count - 1, 0), "
                "    status = CASE WHEN fulfilled_count - 1 >= min_count THEN 'fulfilled' "
                "                  WHEN fulfilled_count - 1 > 0 THEN 'partial' "
                "                  ELSE 'pending' END "
                "WHERE id = :id"
            ),
            {"id": d.matched_checklist_item_id},
        )
    await repo.soft_delete(d)
    await cq.message.edit_text(f"✓ Документ #{d.id} удалён.")
    await cq.answer()


@router.callback_query(F.data.startswith("doc:edit:"))
async def cb_edit(
    cq: CallbackQuery, state: FSMContext, session: AsyncSession,
) -> None:
    if cq.message is None or not isinstance(cq.message, Message) or cq.data is None:
        return
    parts = cq.data.split(":")
    # Forms: doc:edit:menu:<id>  or  doc:edit:<field>:<id>
    if parts[2] == "menu":
        doc_id = int(parts[3])
        await cq.message.edit_reply_markup(reply_markup=inline_kb.doc_edit_menu(doc_id))
        await cq.answer()
        return
    field, doc_id_s = parts[2], parts[3]
    doc_id = int(doc_id_s)
    if field == "type":
        await cq.message.edit_reply_markup(
            reply_markup=inline_kb.doc_type_picker(doc_id),
        )
        await cq.answer()
        return
    # text input for other fields
    await state.set_state(Upload.editing_field)
    await state.update_data(doc_id=doc_id, field=field)
    field_labels = {
        "cp_unp": "УНП контрагента (9 цифр)",
        "cp_name": "название контрагента",
        "number": "номер документа",
        "date": "дату документа (YYYY-MM-DD)",
        "total": "сумму и (опционально) НДС через пробел",
    }
    await cq.message.answer(
        f"Введите {field_labels.get(field, field)} или /cancel:"
    )
    await cq.answer()


@router.callback_query(F.data.startswith("doc:set_type:"))
async def cb_set_type(
    cq: CallbackQuery, session: AsyncSession,
) -> None:
    if cq.message is None or not isinstance(cq.message, Message) or cq.data is None:
        return
    parts = cq.data.split(":")
    doc_id = int(parts[2])
    code = parts[3]
    d = await DocumentsRepo(session).get_active(doc_id)
    if d is None:
        await cq.answer("Не найден.", show_alert=True)
        return
    stmt = select(DocumentType).where(DocumentType.code == code)
    dt = (await session.execute(stmt)).scalar_one_or_none()
    if dt is None:
        await cq.answer("Тип не найден.", show_alert=True)
        return
    d.doc_type_id = dt.id
    await session.flush()
    text, kb = render_document_card(d)
    await cq.message.edit_text(text, reply_markup=kb)
    await cq.answer("Тип обновлён.")


@router.message(StateFilter(Upload.editing_field))
async def on_edit_text(
    message: Message, state: FSMContext, session: AsyncSession,
) -> None:
    data = await state.get_data()
    field = str(data["field"])
    doc_id = int(data["doc_id"])
    d = await DocumentsRepo(session).get_active(doc_id)
    if d is None:
        await state.clear()
        await message.answer("Документ исчез.")
        return
    text = (message.text or "").strip()
    try:
        if field == "cp_unp":
            if not text.isdigit() or len(text) != 9:
                raise ValueError("УНП = 9 цифр")
            d.counterparty_unp = text
        elif field == "cp_name":
            d.counterparty_name = text
        elif field == "number":
            d.doc_number = text
        elif field == "date":
            d.doc_date = _date.fromisoformat(text)
        elif field == "total":
            parts = text.replace(",", ".").split()
            d.total_amount = Decimal(parts[0])
            if len(parts) > 1:
                d.vat_amount = Decimal(parts[1])
        else:
            raise ValueError(f"unknown field: {field}")
    except (ValueError, InvalidOperation) as e:
        await message.answer(f"Ошибка: {e}. Попробуйте ещё раз или /cancel.")
        return
    await session.flush()
    await state.clear()
    text_card, kb = render_document_card(d)
    await message.answer(text_card, reply_markup=kb)
