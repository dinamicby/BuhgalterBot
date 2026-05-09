from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buhgalterbot.core.models import Counterparty
from buhgalterbot.core.services.name_normalizer import normalize_name


class CounterpartiesRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, *, company_id: int, unp: str, name: str) -> Counterparty:
        cp = Counterparty(
            company_id=company_id, unp=unp, name=name,
            name_normalized=normalize_name(name),
        )
        self.session.add(cp)
        await self.session.flush()
        return cp

    async def get(self, cp_id: int) -> Counterparty | None:
        return await self.session.get(Counterparty, cp_id)

    async def find_by_unp(self, company_id: int, unp: str) -> Counterparty | None:
        stmt = select(Counterparty).where(
            Counterparty.company_id == company_id,
            Counterparty.unp == unp,
            Counterparty.archived_at.is_(None),
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_active(self, company_id: int) -> Sequence[Counterparty]:
        stmt = (
            select(Counterparty)
            .where(
                Counterparty.company_id == company_id,
                Counterparty.archived_at.is_(None),
            )
            .order_by(Counterparty.name)
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def update(self, cp: Counterparty, *, name: str, unp: str) -> Counterparty:
        cp.name = name
        cp.unp = unp
        cp.name_normalized = normalize_name(name)
        await self.session.flush()
        return cp

    async def archive(self, cp: Counterparty) -> Counterparty:
        cp.archived_at = datetime.now(UTC)
        await self.session.flush()
        return cp
