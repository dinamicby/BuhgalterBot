from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from buhgalterbot.core.domain.enums import ExtractionStatus
from buhgalterbot.core.domain.extraction import ExtractionResult
from buhgalterbot.core.models import Document


def render_document_card(
    doc: Document, result: ExtractionResult | None = None,
    *, status: ExtractionStatus | None = None,
) -> tuple[str, InlineKeyboardMarkup]:
    """Renders a Telegram message card for an uploaded document.

    Will be expanded in Task 38 with full edit/download/delete buttons.
    """
    lines = [f"📄 <b>#{doc.id}</b> {doc.original_filename}"]
    if result and result.doc_type:
        lines.append(f"Тип: {result.doc_type.value}")
    if doc.doc_number:
        lines.append(f"№ {doc.doc_number} от {doc.doc_date or '—'}")
    if doc.counterparty_name:
        lines.append(
            f"Контрагент: {doc.counterparty_name} (УНП {doc.counterparty_unp or '—'})"
        )
    if doc.total_amount is not None:
        lines.append(
            f"Сумма: {doc.total_amount} {doc.currency or ''} (НДС {doc.vat_amount or 0})"
        )
    if status == ExtractionStatus.MANUAL:
        lines.append("\n⚠ Реквизиты распознаны неуверенно. Проверьте.")
    elif status == ExtractionStatus.FAILED:
        lines.append("\n❌ Не удалось распознать. Укажите реквизиты вручную.")

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="👁 Посмотреть", callback_data=f"doc:view:{doc.id}"),
            InlineKeyboardButton(text="⬇ Скачать", callback_data=f"doc:dl:{doc.id}"),
        ],
        [
            InlineKeyboardButton(text="✏️ Изменить", callback_data=f"doc:edit:menu:{doc.id}"),
            InlineKeyboardButton(text="🗑 Удалить", callback_data=f"doc:del:{doc.id}"),
        ],
    ])
    return "\n".join(lines), kb
