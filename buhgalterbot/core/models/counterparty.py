from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from buhgalterbot.core.models.base import Base, TimestampMixin


class Counterparty(Base, TimestampMixin):
    __tablename__ = "counterparties"
    __table_args__ = (
        Index(
            "uq_counterparties_company_unp_active",
            "company_id",
            "unp",
            unique=True,
            postgresql_where="archived_at IS NULL",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False
    )
    unp: Mapped[str] = mapped_column(String(9), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    name_normalized: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
