import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from buhgalterbot.core.models import Base
from buhgalterbot.core.repos.companies import CompaniesRepo


@pytest.mark.integration
async def test_companies_add_get_list(async_engine):
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(async_engine, expire_on_commit=False)
    async with factory() as s:
        repo = CompaniesRepo(s)
        a = await repo.add(slug="romashka", name="ООО Ромашка", unp="100000001")
        b = await repo.add(slug="lutik", name="ООО Лютик", unp="100000002")
        await s.commit()

        got = await repo.get(a.id)
        assert got is not None and got.name == "ООО Ромашка"

        by_slug = await repo.get_by_slug("lutik")
        assert by_slug is not None and by_slug.id == b.id

        all_co = await repo.list_all()
        assert {c.slug for c in all_co} == {"romashka", "lutik"}
