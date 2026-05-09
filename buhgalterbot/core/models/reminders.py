from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from buhgalterbot.core.models.base import Base, TimestampMixin


class RemindersSchedule(Base):
    __tablename__ = "reminders_schedule"

    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), primary_key=True
    )
    day_of_month: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    hour: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ReminderLog(Base, TimestampMixin):
    __tablename__ = "reminder_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    period: Mapped[date] = mapped_column(Date, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    missing_items_count: Mapped[int] = mapped_column(Integer, nullable=False)
    chat_message_ids: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
