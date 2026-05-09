import pytest
from sqlalchemy import text


@pytest.mark.integration
async def test_database_alive(async_session) -> None:
    result = await async_session.execute(text("SELECT 1"))
    assert result.scalar_one() == 1
