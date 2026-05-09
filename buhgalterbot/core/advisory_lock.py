from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection


def key_for(name: str) -> int:
    """Deterministic 64-bit signed int from a name."""
    h = hashlib.blake2b(name.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(h, byteorder="big", signed=True)


@asynccontextmanager
async def advisory_lock(conn: AsyncConnection, name: str) -> AsyncIterator[None]:
    key = key_for(name)
    await conn.execute(text("SELECT pg_advisory_lock(:k)"), {"k": key})
    try:
        yield
    finally:
        await conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": key})
