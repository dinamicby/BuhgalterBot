import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from buhgalterbot.core.models import Base
from buhgalterbot.core.repos.companies import CompaniesRepo
from buhgalterbot.core.repos.counterparties import CounterpartiesRepo


@pytest.mark.integration
async def test_counterparties_crud(async_engine):
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(async_engine, expire_on_commit=False)
    async with factory() as s:
        co = await CompaniesRepo(s).add(slug="r", name="ООО Ромашка", unp="100000001")
        await s.commit()

        repo = CounterpartiesRepo(s)
        cp = await repo.add(company_id=co.id, unp="192345678", name="ИП Иванов И.И.")
        await s.commit()
        assert cp.name_normalized == "иванов и и"

        found = await repo.find_by_unp(co.id, "192345678")
        assert found is not None and found.id == cp.id

        await repo.archive(cp)
        await s.commit()
        assert (await repo.find_by_unp(co.id, "192345678")) is None

        # Same UNP can be re-created after archival (partial unique index)
        cp2 = await repo.add(company_id=co.id, unp="192345678", name="ИП Иванов II")
        await s.commit()
        assert cp2.id != cp.id
