from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from buhgalterbot.core.models.base import Base, SoftDeleteMixin, TimestampMixin


class Document(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "documents"
    __table_args__ = (
        Index(
            "ix_documents_company_period_active",
            "company_id",
            "period",
            postgresql_where="deleted_at IS NULL",
        ),
        Index(
            "uq_documents_company_tg_unique_active",
            "company_id",
            "tg_file_unique_id",
            unique=True,
            postgresql_where="deleted_at IS NULL",
        ),
        Index(
            "uq_documents_company_sha_active",
            "company_id",
            "content_sha256",
            unique=True,
            postgresql_where="deleted_at IS NULL",
        ),
        Index(
            "ix_documents_extraction_status",
            "extraction_status",
            postgresql_where="extraction_status IN ('pending','manual','failed')",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False
    )
    period: Mapped[date] = mapped_column(Date, nullable=False)
    uploaded_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    tg_file_id: Mapped[str] = mapped_column(String(255), nullable=False)
    tg_file_unique_id: Mapped[str] = mapped_column(String(64), nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)

    yadisk_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(nullable=False)

    doc_type_id: Mapped[int | None] = mapped_column(ForeignKey("document_types.id"))
    doc_number: Mapped[str | None] = mapped_column(String(64))
    doc_date: Mapped[date | None] = mapped_column(Date)
    counterparty_unp: Mapped[str | None] = mapped_column(String(9))
    counterparty_name: Mapped[str | None] = mapped_column(String(255))
    total_amount: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    vat_amount: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    currency: Mapped[str | None] = mapped_column(
        Enum("BYN", "USD", "EUR", "RUB", "OTHER", name="currency")
    )

    extraction_status: Mapped[str] = mapped_column(
        Enum("pending", "done", "failed", "manual", name="extraction_status"),
        nullable=False,
        default="pending",
    )
    extraction_raw: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    matched_checklist_item_id: Mapped[int | None] = mapped_column(
        ForeignKey("checklist_items.id", ondelete="SET NULL")
    )

    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    file_missing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
