from __future__ import annotations

from redis.asyncio import Redis

KEY_TPL = "active_company:{tg_id}"


class ActiveCompanyService:
    def __init__(self, redis: Redis, ttl_seconds: int = 86400 * 30) -> None:
        self._redis = redis
        self._ttl = ttl_seconds

    async def get(self, tg_id: int) -> int | None:
        v = await self._redis.get(KEY_TPL.format(tg_id=tg_id))
        return int(v) if v else None

    async def set(self, tg_id: int, company_id: int) -> None:
        await self._redis.set(KEY_TPL.format(tg_id=tg_id), company_id, ex=self._ttl)

    async def clear(self, tg_id: int) -> None:
        await self._redis.delete(KEY_TPL.format(tg_id=tg_id))
