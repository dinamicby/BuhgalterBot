from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from buhgalterbot.core.domain.enums import Currency, Direction, DocTypeCode
from buhgalterbot.core.services.escf_parser import EscfParseError, EscfXmlParser


def _load() -> bytes:
    return (Path(__file__).parents[1] / "fixtures" / "escf_sample.xml").read_bytes()


def test_escf_parses_outgoing_when_own_unp_is_provider():
    r = EscfXmlParser().parse(_load(), own_unp="100000001")
    assert r.doc_type == DocTypeCode.ESCF_OUT
    assert r.direction == Direction.OUT
    assert r.doc_number == "EX-12345"
    assert r.doc_date == date(2026, 4, 12)
    assert r.counterparty_unp == "192345678"
    assert r.counterparty_name == "ИП Иванов И.И."
    assert r.total_amount == Decimal("1500.00")
    assert r.vat_amount == Decimal("250.00")
    assert r.currency == Currency.BYN
    assert r.confidence == 1.0


def test_escf_parses_incoming_when_own_unp_is_recipient():
    r = EscfXmlParser().parse(_load(), own_unp="192345678")
    assert r.doc_type == DocTypeCode.ESCF_IN
    assert r.direction == Direction.IN
    assert r.counterparty_unp == "100000001"


def test_escf_invalid_xml_raises():
    with pytest.raises(EscfParseError):
        EscfXmlParser().parse(b"<not-an-issuance/>", own_unp="100000001")
