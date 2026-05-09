from datetime import date
from decimal import Decimal

import pytest

from buhgalterbot.core.domain.enums import Currency, DocTypeCode
from buhgalterbot.core.domain.extraction import ExtractionResult


def test_extraction_result_is_immutable():
    r = ExtractionResult(doc_type=DocTypeCode.TTN1, confidence=0.9)
    with pytest.raises(Exception):  # frozen dataclass raises FrozenInstanceError
        r.confidence = 0.5  # type: ignore[misc]


def test_is_confident_threshold():
    assert ExtractionResult(confidence=0.7).is_confident is True
    assert ExtractionResult(confidence=0.69).is_confident is False
    assert ExtractionResult(confidence=1.0).is_confident is True


def test_extraction_result_full_payload():
    r = ExtractionResult(
        doc_type=DocTypeCode.TTN1,
        doc_number="137",
        doc_date=date(2026, 4, 12),
        counterparty_unp="192345678",
        counterparty_name="ИП Иванов И.И.",
        currency=Currency.BYN,
        total_amount=Decimal("1500.00"),
        vat_amount=Decimal("250.00"),
        confidence=0.92,
    )
    assert r.is_confident
    assert r.total_amount == Decimal("1500.00")
