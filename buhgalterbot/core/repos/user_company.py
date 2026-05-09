from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from buhgalterbot.core.models import Company, User, UserCompany


class UserCompanyRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def link(self, user_id: int, company_id: int) -> None:
        existing = await self.session.get(UserCompany, (user_id, company_id))
        if existing:
            return
        self.session.add(UserCompany(user_id=user_id, company_id=company_id))
        await self.session.flush()

    async def unlink(self, user_id: int, company_id: int) -> None:
        await self.session.execute(
            delete(UserCompany).where(
                UserCompany.user_id == user_id,
                UserCompany.company_id == company_id,
            )
        )
        await self.session.flush()

    async def companies_for_user(self, user_id: int) -> Sequence[Company]:
        stmt = (
            select(Company)
            .join(UserCompany, UserCompany.company_id == Company.id)
            .where(UserCompany.user_id == user_id)
            .order_by(Company.name)
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def users_for_company(self, company_id: int) -> Sequence[User]:
        stmt = (
            select(User)
            .join(UserCompany, UserCompany.user_id == User.id)
            .where(UserCompany.company_id == company_id)
            .order_by(User.full_name)
        )
        return (await self.session.execute(stmt)).scalars().all()
