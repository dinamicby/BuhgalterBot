from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiolimiter import AsyncLimiter

from buhgalterbot.core.domain.enums import Direction, DocTypeCode
from buhgalterbot.core.services.gemini_extractor import (
    GeminiExtractor,
    _payload_to_result,
)


def test_payload_to_result_full():
    r = _payload_to_result({
        "doc_type": "TTN1", "doc_number": "137",
        "doc_date": "2026-04-12",
        "counterparty_unp": "192345678", "counterparty_name": "ИП И",
        "own_unp": "100000001", "direction": "IN", "currency": "BYN",
        "total_amount": 1500.0, "vat_amount": 250.0, "confidence": 0.92,
    })
    assert r.doc_type == DocTypeCode.TTN1
    assert r.doc_date == date(2026, 4, 12)
    assert r.total_amount == Decimal("1500.0")
    assert r.is_confident
    assert r.direction == Direction.IN


def test_payload_to_result_handles_nulls():
    r = _payload_to_result({"doc_type": "OTHER", "confidence": 0.3})
    assert r.doc_type == DocTypeCode.OTHER
    assert r.doc_number is None
    assert r.is_confident is False


async def test_extract_returns_invalid_json_as_manual():
    ext = GeminiExtractor.__new__(GeminiExtractor)
    ext._model = "x"
    ext._rpm = AsyncLimiter(100, 60)
    ext._client = SimpleNamespace(
        aio=SimpleNamespace(
            models=SimpleNamespace(
                generate_content=AsyncMock(return_value=SimpleNamespace(text="not json"))
            )
        )
    )
    r = await ext.extract(content=b"x", mime="application/pdf")
    assert r.doc_type == DocTypeCode.OTHER
    assert r.confidence == 0.0
    assert "invalid JSON" in r.notes
