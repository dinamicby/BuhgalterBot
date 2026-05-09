from __future__ import annotations

from datetime import date

from sqlalchemy import Date, Enum, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from buhgalterbot.core.models.base import Base, TimestampMixin


class ChecklistItem(Base, TimestampMixin):
    __tablename__ = "checklist_items"
    __table_args__ = (
        UniqueConstraint("company_id", "period", "template_id"),
        Index("ix_checklist_items_company_period", "company_id", "period"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    period: Mapped[date] = mapped_column(Date, nullable=False)
    template_id: Mapped[int | None] = mapped_column(
        ForeignKey("checklist_templates.id", ondelete="RESTRICT")
    )
    kind: Mapped[str] = mapped_column(
        Enum("specific", "count", name="checklist_kind", create_type=False),
        nullable=False,
    )
    document_type_id: Mapped[int] = mapped_column(
        ForeignKey("document_types.id"), nullable=False
    )
    counterparty_id: Mapped[int | None] = mapped_column(ForeignKey("counterparties.id"))
    min_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    description: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    status: Mapped[str] = mapped_column(
        Enum("pending", "fulfilled", "partial", name="checklist_item_status"),
        nullable=False,
        default="pending",
    )
    fulfilled_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
