from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buhgalterbot.core.models import Company


class CompaniesRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, *, slug: str, name: str, unp: str) -> Company:
        company = Company(slug=slug, name=name, unp=unp)
        self.session.add(company)
        await self.session.flush()
        return company

    async def get(self, company_id: int) -> Company | None:
        return await self.session.get(Company, company_id)

    async def get_by_slug(self, slug: str) -> Company | None:
        stmt = select(Company).where(Company.slug == slug)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_all(self) -> Sequence[Company]:
        stmt = select(Company).order_by(Company.name)
        return (await self.session.execute(stmt)).scalars().all()

    async def update(self, company: Company, *, name: str, unp: str) -> Company:
        company.name = name
        company.unp = unp
        await self.session.flush()
        return company
