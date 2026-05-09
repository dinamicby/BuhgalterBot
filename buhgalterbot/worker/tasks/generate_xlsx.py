from __future__ import annotations

from typing import Any


async def generate_xlsx(
    ctx: dict[str, Any], *, company_id: int, period_iso: str, requested_by_tg: int,
) -> str:
    raise NotImplementedError("M4 task")
