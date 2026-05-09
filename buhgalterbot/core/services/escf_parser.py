from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from lxml import etree

from buhgalterbot.core.domain.enums import Currency, Direction, DocTypeCode
from buhgalterbot.core.domain.extraction import ExtractionResult


class EscfParseError(ValueError):
    pass


class EscfXmlParser:
    """Parses ЭСЧФ XML from portal.nalog.gov.by/escf.

    Namespace-tolerant: matches by local-name() so the same code works with
    or without xmlns declarations.
    """

    def parse(self, raw: bytes, *, own_unp: str | None = None) -> ExtractionResult:
        try:
            root = etree.fromstring(raw)
        except etree.XMLSyntaxError as e:
            raise EscfParseError(f"invalid XML: {e}") from e

        if not _local(root).endswith("issuance"):
            raise EscfParseError("root element is not <issuance>")

        number = _text(root, "general/number")
        date_str = _text(root, "general/dateIssuance")
        provider_unp = _text(root, "provider/unp")
        provider_name = _text(root, "provider/name")
        recipient_unp = _text(root, "recipient/unp")
        recipient_name = _text(root, "recipient/name")
        total = _text(root, "totals/totalCostVat")
        vat = _text(root, "totals/totalVat")

        if not (number and date_str and provider_unp and recipient_unp):
            raise EscfParseError("missing required ESCF fields")

        if own_unp and own_unp == provider_unp:
            direction = Direction.OUT
            doc_type = DocTypeCode.ESCF_OUT
            counterparty_unp = recipient_unp
            counterparty_name = recipient_name
        elif own_unp and own_unp == recipient_unp:
            direction = Direction.IN
            doc_type = DocTypeCode.ESCF_IN
            counterparty_unp = provider_unp
            counterparty_name = provider_name
        else:
            direction = Direction.UNKNOWN
            doc_type = DocTypeCode.ESCF_OUT  # default
            counterparty_unp = recipient_unp
            counterparty_name = recipient_name

        try:
            return ExtractionResult(
                doc_type=doc_type,
                doc_number=number,
                doc_date=date.fromisoformat(date_str),
                counterparty_unp=counterparty_unp,
                counterparty_name=counterparty_name,
                own_unp=own_unp,
                direction=direction,
                currency=Currency.BYN,
                total_amount=Decimal(total) if total else None,
                vat_amount=Decimal(vat) if vat else None,
                confidence=1.0,
            )
        except (ValueError, InvalidOperation) as e:
            raise EscfParseError(f"failed to coerce numbers/dates: {e}") from e


def _local(el: etree._Element) -> str:
    tag = el.tag
    if isinstance(tag, str):
        return tag.split("}")[-1]
    return ""


def _text(root: etree._Element, path: str) -> str | None:
    parts = path.split("/")
    cur: list[etree._Element] = [root]
    for p in parts:
        nxt: list[etree._Element] = []
        for c in cur:
            for ch in c:
                if _local(ch) == p:
                    nxt.append(ch)
        cur = nxt
        if not cur:
            return None
    text = cur[0].text
    return text.strip() if text else None
