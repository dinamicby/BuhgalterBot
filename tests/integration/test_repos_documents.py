from datetime import UTC, date, datetime

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from buhgalterbot.core.models import Base
from buhgalterbot.core.repos.companies import CompaniesRepo
from buhgalterbot.core.repos.documents import DocumentsRepo
from buhgalterbot.core.repos.users import UsersRepo


@pytest.mark.integration
async def test_documents_dedup_lookup(async_engine):
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(async_engine, expire_on_commit=False)
    async with factory() as s:
        co = await CompaniesRepo(s).add(slug="r", name="Ромашка", unp="100000001")
        u, _ = await UsersRepo(s).get_or_create_by_tg(111, full_name="A")
        await s.commit()

        repo = DocumentsRepo(s)
        d = await repo.add(
            company_id=co.id, period=date(2026, 4, 1),
            uploaded_by_user_id=u.id, uploaded_at=datetime.now(UTC),
            tg_file_id="t", tg_file_unique_id="uniq", content_sha256="0"*64,
            yadisk_path="/p", original_filename="f.pdf", mime_type="application/pdf",
            size_bytes=1, extraction_status="pending",
        )
        await s.commit()
        assert (await repo.find_by_tg_unique(co.id, "uniq")) is not None
        assert (await repo.find_by_sha(co.id, "0"*64)) is not None
        await repo.soft_delete(d)
        await s.commit()
        assert (await repo.find_by_tg_unique(co.id, "uniq")) is None
        # active getter respects soft-delete
        assert (await repo.get(d.id)) is not None  # raw get returns even deleted
        assert (await repo.get_active(d.id)) is None
