from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from buhgalterbot.core.domain.enums import Currency, Direction, DocTypeCode


@dataclass(frozen=True, kw_only=True)
class ExtractionResult:
    doc_type: DocTypeCode = DocTypeCode.OTHER
    doc_number: str | None = None
    doc_date: date | None = None
    counterparty_unp: str | None = None
    counterparty_name: str | None = None
    own_unp: str | None = None
    direction: Direction = Direction.UNKNOWN
    currency: Currency | None = None
    total_amount: Decimal | None = None
    vat_amount: Decimal | None = None
    confidence: float = 0.0
    notes: str = ""
    raw: dict[str, object] = field(default_factory=dict)

    @property
    def is_confident(self) -> bool:
        return self.confidence >= 0.7
