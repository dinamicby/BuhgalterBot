from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buhgalterbot.core.domain.enums import ExtractionStatus
from buhgalterbot.core.models import Document


class DocumentsRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, **kwargs: object) -> Document:
        doc = Document(**kwargs)
        self.session.add(doc)
        await self.session.flush()
        return doc

    async def get(self, doc_id: int) -> Document | None:
        return await self.session.get(Document, doc_id)

    async def get_active(self, doc_id: int) -> Document | None:
        d = await self.session.get(Document, doc_id)
        return d if (d and d.deleted_at is None) else None

    async def find_by_tg_unique(self, company_id: int, tg_unique: str) -> Document | None:
        stmt = select(Document).where(
            Document.company_id == company_id,
            Document.tg_file_unique_id == tg_unique,
            Document.deleted_at.is_(None),
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def find_by_sha(self, company_id: int, sha: str) -> Document | None:
        stmt = select(Document).where(
            Document.company_id == company_id,
            Document.content_sha256 == sha,
            Document.deleted_at.is_(None),
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_for_period(
        self, company_id: int, period: date,
    ) -> Sequence[Document]:
        stmt = (
            select(Document)
            .where(
                Document.company_id == company_id,
                Document.period == period,
                Document.deleted_at.is_(None),
            )
            .order_by(Document.uploaded_at.desc())
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def soft_delete(self, doc: Document) -> Document:
        doc.deleted_at = datetime.now(UTC)
        await self.session.flush()
        return doc

    async def update_extraction(
        self,
        doc: Document,
        *,
        status: ExtractionStatus,
        doc_type_id: int | None = None,
        doc_number: str | None = None,
        doc_date: date | None = None,
        counterparty_unp: str | None = None,
        counterparty_name: str | None = None,
        total_amount: Decimal | None = None,
        vat_amount: Decimal | None = None,
        currency: str | None = None,
        extraction_raw: dict[str, object] | None = None,
    ) -> Document:
        doc.extraction_status = status.value
        doc.doc_type_id = doc_type_id
        doc.doc_number = doc_number
        doc.doc_date = doc_date
        doc.counterparty_unp = counterparty_unp
        doc.counterparty_name = counterparty_name
        doc.total_amount = total_amount
        doc.vat_amount = vat_amount
        doc.currency = currency
        if extraction_raw is not None:
            doc.extraction_raw = extraction_raw
        await self.session.flush()
        return doc

    async def update_yadisk_path(self, doc: Document, new_path: str) -> Document:
        doc.yadisk_path = new_path
        await self.session.flush()
        return doc
