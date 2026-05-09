from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buhgalterbot.core.domain.enums import UserStatus
from buhgalterbot.core.models import User


class UsersRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_or_create_by_tg(
        self, telegram_id: int, *, full_name: str
    ) -> tuple[User, bool]:
        stmt = select(User).where(User.telegram_id == telegram_id)
        existing = (await self.session.execute(stmt)).scalar_one_or_none()
        if existing:
            if full_name and existing.full_name != full_name:
                existing.full_name = full_name
                await self.session.flush()
            return existing, False
        user = User(
            telegram_id=telegram_id, full_name=full_name,
            status=UserStatus.PENDING.value,
        )
        self.session.add(user)
        await self.session.flush()
        return user, True

    async def get_by_tg(self, telegram_id: int) -> User | None:
        stmt = select(User).where(User.telegram_id == telegram_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_by_id(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def list_pending(self) -> Sequence[User]:
        stmt = select(User).where(User.status == UserStatus.PENDING.value).order_by(User.created_at)
        return (await self.session.execute(stmt)).scalars().all()

    async def list_active(self) -> Sequence[User]:
        stmt = select(User).where(User.status == UserStatus.ACTIVE.value).order_by(User.full_name)
        return (await self.session.execute(stmt)).scalars().all()

    async def set_status(self, user: User, status: UserStatus) -> User:
        user.status = status.value
        await self.session.flush()
        return user
