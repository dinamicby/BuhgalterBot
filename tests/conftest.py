from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Iterator

import pytest
from pytest_postgresql import factories
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

# Сетевой Postgres для интеграционных тестов; локально — docker-compose.dev.yml.
# postgresql_noproc — подключается к уже запущенному Postgres (не запускает pg_ctl).
postgresql_noproc = factories.postgresql_noproc(
    host="127.0.0.1",
    port=5432,
    user="buh",
    password="buh",
    dbname="buh_test",
)
postgresql = factories.postgresql("postgresql_noproc")


@pytest.fixture
def event_loop() -> Iterator[asyncio.AbstractEventLoop]:
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def async_engine(postgresql) -> AsyncIterator[AsyncEngine]:
    info = postgresql.info
    dsn = (
        f"postgresql+asyncpg://{info.user}:{info.password}"
        f"@{info.host}:{info.port}/{info.dbname}"
    )
    engine = create_async_engine(dsn, echo=False, pool_pre_ping=True)
    yield engine
    await engine.dispose()


@pytest.fixture
async def async_session(async_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    factory = async_sessionmaker(async_engine, expire_on_commit=False)
    async with factory() as session:
        yield session
