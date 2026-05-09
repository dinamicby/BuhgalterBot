import asyncio

import pytest

from buhgalterbot.core.advisory_lock import advisory_lock


@pytest.mark.integration
async def test_advisory_lock_blocks_second_holder(async_engine):
    held = asyncio.Event()
    finished = asyncio.Event()

    async def holder():
        async with async_engine.connect() as c1, advisory_lock(c1, "test:lock"):
            held.set()
            await asyncio.sleep(0.5)
        finished.set()

    async def waiter():
        await held.wait()
        async with async_engine.connect() as c2:
            t0 = asyncio.get_event_loop().time()
            async with advisory_lock(c2, "test:lock"):
                elapsed = asyncio.get_event_loop().time() - t0
                assert elapsed >= 0.3, "lock did not block second holder"

    await asyncio.gather(holder(), waiter())
    assert finished.is_set()
