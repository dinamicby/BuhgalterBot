from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from buhgalterbot.core.models.base import Base, TimestampMixin


class PublishedLink(Base, TimestampMixin):
    __tablename__ = "published_links"
    __table_args__ = (
        Index(
            "ix_published_links_expires_active",
            "expires_at",
            postgresql_where="unpublished_at IS NULL",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    yadisk_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    public_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    purpose: Mapped[str] = mapped_column(
        Enum("download", "export", name="published_link_purpose"), nullable=False
    )
    created_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    unpublished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
