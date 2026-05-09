import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from buhgalterbot.core.domain.enums import UserStatus
from buhgalterbot.core.models import Base
from buhgalterbot.core.repos.companies import CompaniesRepo
from buhgalterbot.core.repos.user_company import UserCompanyRepo
from buhgalterbot.core.repos.users import UsersRepo


@pytest.mark.integration
async def test_users_get_or_create(async_engine):
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(async_engine, expire_on_commit=False)
    async with factory() as s:
        repo = UsersRepo(s)
        u, created = await repo.get_or_create_by_tg(111, full_name="Alice")
        assert created
        assert u.status == "pending"
        u2, created2 = await repo.get_or_create_by_tg(111, full_name="Alice")
        assert not created2
        assert u2.id == u.id


@pytest.mark.integration
async def test_user_company_link_unlink(async_engine):
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(async_engine, expire_on_commit=False)
    async with factory() as s:
        users = UsersRepo(s)
        cos = CompaniesRepo(s)
        uc = UserCompanyRepo(s)

        u, _ = await users.get_or_create_by_tg(222, full_name="Bob")
        await users.set_status(u, UserStatus.ACTIVE)
        c1 = await cos.add(slug="a", name="A", unp="100000001")
        c2 = await cos.add(slug="b", name="B", unp="100000002")
        await s.commit()

        await uc.link(u.id, c1.id)
        await uc.link(u.id, c2.id)
        await s.commit()

        cs = await uc.companies_for_user(u.id)
        assert {c.slug for c in cs} == {"a", "b"}

        await uc.unlink(u.id, c1.id)
        await s.commit()
        cs2 = await uc.companies_for_user(u.id)
        assert {c.slug for c in cs2} == {"b"}
