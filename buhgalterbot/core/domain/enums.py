from __future__ import annotations

from enum import StrEnum


class DocTypeCode(StrEnum):
    TTN1 = "TTN1"
    TN2 = "TN2"
    ESCF_IN = "ESCF_IN"
    ESCF_OUT = "ESCF_OUT"
    AKT_VR = "AKT_VR"
    INVOICE = "INVOICE"
    OTHER = "OTHER"


class Direction(StrEnum):
    IN = "IN"
    OUT = "OUT"
    UNKNOWN = "UNKNOWN"


class Currency(StrEnum):
    BYN = "BYN"
    USD = "USD"
    EUR = "EUR"
    RUB = "RUB"
    OTHER = "OTHER"


class ExtractionStatus(StrEnum):
    PENDING = "pending"
    DONE = "done"
    FAILED = "failed"
    MANUAL = "manual"


class UserStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    DISABLED = "disabled"


class ChecklistKind(StrEnum):
    SPECIFIC = "specific"
    COUNT = "count"


class ChecklistItemStatus(StrEnum):
    PENDING = "pending"
    FULFILLED = "fulfilled"
    PARTIAL = "partial"
