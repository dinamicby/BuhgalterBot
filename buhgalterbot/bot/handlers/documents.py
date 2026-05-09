from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy import text as sql_text
from sqlalchemy.ext.asyncio import AsyncSession

from buhgalterbot.bot.views import render_document_card
from buhgalterbot.core.repos.documents import DocumentsRepo
from buhgalterbot.core.services.yadisk import YadiskService

router = Router(name="documents")
log = structlog.get_logger("bot.documents")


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
