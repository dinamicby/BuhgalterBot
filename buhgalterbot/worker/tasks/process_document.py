from __future__ import annotations

from pathlib import Path
from typing import Any

import structlog
from sqlalchemy import select

from buhgalterbot.core.domain.enums import ExtractionStatus
from buhgalterbot.core.models import Company, DocumentType, User
from buhgalterbot.core.repos.documents import DocumentsRepo
from buhgalterbot.core.services.yadisk_paths import (
    final_path,
    manual_path,
    unprocessed_path,
)
from buhgalterbot.worker.context import WorkerContext

log = structlog.get_logger("worker.process_document")


async def process_document(
    ctx: dict[str, Any], *, doc_id: int, tmp_path: str,
) -> None:
    """Process an uploaded document end-to-end:
       1. Upload to Y.Disk under _unprocessed/.
       2. Extract reqs (XML or Gemini).
       3. Move to final path based on doc_type and confidence.
       4. Update DB + send card to user.
    """
    wctx: WorkerContext = ctx["wctx"]
    tmp = Path(tmp_path)

    async with wctx.session_factory() as s:
        docs = DocumentsRepo(s)
        doc = await docs.get(doc_id)
        if doc is None or doc.deleted_at is not None:
            log.info("doc.skip_deleted_or_missing", doc_id=doc_id)
            tmp.unlink(missing_ok=True)  # noqa: ASYNC240
            return
        co = await s.get(Company, doc.company_id)
        if co is None:
            log.error("doc.company_missing", doc_id=doc_id)
            tmp.unlink(missing_ok=True)  # noqa: ASYNC240
            return
        company_slug = co.slug
        company_unp = co.unp
        period = doc.period
        original_filename = doc.original_filename
        mime_type = doc.mime_type
        uploaded_by_user_id = doc.uploaded_by_user_id

    # Upload to _unprocessed/
    unproc = unprocessed_path(
        wctx.yadisk.base, company_slug, period, doc_id, original_filename
    )
    try:
        await wctx.yadisk.upload(tmp, unproc, overwrite=True)
    except Exception:
        log.exception("yadisk.upload_failed", doc_id=doc_id)
        async with wctx.session_factory() as s:
            d = await DocumentsRepo(s).get_active(doc_id)
            if d is not None:
                d.extraction_status = ExtractionStatus.FAILED.value
                await s.commit()
        tmp.unlink(missing_ok=True)  # noqa: ASYNC240
        return

    async with wctx.session_factory() as s:
        d = await DocumentsRepo(s).get_active(doc_id)
        if d is not None:
            d.yadisk_path = unproc
            await s.commit()

    # Extract (outside DB transaction — may take 5-15s)
    try:
        result = await wctx.extractor.extract(
            file_path=tmp, mime=mime_type, own_unp=company_unp,
        )
    except Exception:
        log.exception("extractor.failed", doc_id=doc_id)
        async with wctx.session_factory() as s:
            d = await DocumentsRepo(s).get_active(doc_id)
            if d is not None:
                d.extraction_status = ExtractionStatus.FAILED.value
                await s.commit()
        tmp.unlink(missing_ok=True)  # noqa: ASYNC240
        return

    # Update DB + move file to final destination
    async with wctx.session_factory() as s:
        repo = DocumentsRepo(s)
        d = await repo.get_active(doc_id)
        if d is None:
            log.info("doc.deleted_during_extract", doc_id=doc_id)
            tmp.unlink(missing_ok=True)  # noqa: ASYNC240
            return
        # determine doc_type_id
        stmt = select(DocumentType.id).where(DocumentType.code == result.doc_type.value)
        doc_type_id = (await s.execute(stmt)).scalar_one_or_none()

        if not result.is_confident:
            new_path = manual_path(
                wctx.yadisk.base, company_slug, d.period, d.id, d.original_filename,
            )
            status = ExtractionStatus.MANUAL
        else:
            ext = Path(d.original_filename).suffix or ""
            new_path = final_path(
                wctx.yadisk.base,
                company_slug,
                d.period,
                result.doc_type.value,
                d.id,
                result.doc_number,
                result.doc_date,
                result.counterparty_name,
                ext,
            )
            status = ExtractionStatus.DONE
        try:
            await wctx.yadisk.move(unproc, new_path)
        except Exception:
            log.warning("yadisk.move_failed_keeping_unprocessed", doc_id=d.id)
            new_path = unproc

        await repo.update_extraction(
            d,
            status=status,
            doc_type_id=doc_type_id,
            doc_number=result.doc_number,
            doc_date=result.doc_date,
            counterparty_unp=result.counterparty_unp,
            counterparty_name=result.counterparty_name,
            total_amount=result.total_amount,
            vat_amount=result.vat_amount,
            currency=(result.currency.value if result.currency else None),
            extraction_raw=dict(result.raw) if result.raw else None,
        )
        d.yadisk_path = new_path
        await s.commit()

    tmp.unlink(missing_ok=True)  # noqa: ASYNC240

    # Send card to user (lazy import to avoid circular deps)
    async with wctx.session_factory() as s:
        user = await s.get(User, uploaded_by_user_id)
        if user is None:
            log.warning("doc.user_gone", doc_id=doc_id)
            return
        d = await DocumentsRepo(s).get(doc_id)
        if d is None:
            return
        from buhgalterbot.bot.views import render_document_card
        text_card, kb = render_document_card(d, result, status=status)
    try:
        await wctx.bot.send_message(
            chat_id=user.telegram_id, text=text_card, reply_markup=kb,
        )
    except Exception:
        log.warning("bot.send_card_failed", doc_id=doc_id)
