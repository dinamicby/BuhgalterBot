import pytest

from buhgalterbot.core.db import build_engine, build_session_factory


def test_build_engine_uses_pool_size():
    engine = build_engine("postgresql+asyncpg://u:p@h/d", pool_size=7)
    assert engine.pool.size() == 7


@pytest.mark.integration
async def test_session_factory_yields_session(async_engine):
    factory = build_session_factory(async_engine)
    async with factory() as s:
        from sqlalchemy import text

        v = await s.execute(text("SELECT 42"))
        assert v.scalar_one() == 42
