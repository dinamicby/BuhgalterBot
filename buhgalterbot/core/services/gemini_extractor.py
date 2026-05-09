from __future__ import annotations

import json
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, cast

import structlog
from aiolimiter import AsyncLimiter

from buhgalterbot.core.domain.enums import Currency, Direction, DocTypeCode
from buhgalterbot.core.domain.extraction import ExtractionResult

log = structlog.get_logger("gemini")

EXTRACTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "doc_type": {"type": "string", "enum": [t.value for t in DocTypeCode]},
        "doc_number": {"type": "string", "nullable": True},
        "doc_date": {"type": "string", "nullable": True},
        "counterparty_unp": {"type": "string", "nullable": True},
        "counterparty_name": {"type": "string", "nullable": True},
        "own_unp": {"type": "string", "nullable": True},
        "direction": {"type": "string", "enum": [d.value for d in Direction]},
        "currency": {
            "type": "string", "enum": [c.value for c in Currency], "nullable": True,
        },
        "total_amount": {"type": "number", "nullable": True},
        "vat_amount": {"type": "number", "nullable": True},
        "confidence": {"type": "number"},
        "notes": {"type": "string", "nullable": True},
    },
    "required": ["doc_type", "confidence"],
}

SYSTEM_PROMPT_RU = (
    "Ты — инструмент извлечения реквизитов первичных бухгалтерских "
    "документов Республики Беларусь. Возможные типы: ТТН-1 (TTN1), "  # noqa: RUF001
    "ТН-2 (TN2), ЭСЧФ входящий (ESCF_IN), ЭСЧФ исходящий (ESCF_OUT), "  # noqa: RUF001
    "акт выполненных работ (AKT_VR), счёт-фактура (INVOICE), прочее (OTHER). "
    "УНП — ровно 9 цифр. Суммы — числа в формате 1234.56 (точка как разделитель). "
    "Дата — YYYY-MM-DD. Валюта — BYN/USD/EUR/RUB/OTHER. "
    "Если не уверен — ставь confidence < 0.7 и опиши в notes, что неоднозначно. "
    "Не выдумывай данные: отсутствующие поля — null."  # noqa: RUF001
)


class GeminiExtractor:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        max_rpm: int,
        max_tpm: int = 1_000_000,
    ) -> None:
        from google import genai

        self._model = model
        self._client = genai.Client(api_key=api_key)
        self._rpm = AsyncLimiter(max_rate=max_rpm, time_period=60)

    async def extract(self, *, content: bytes, mime: str) -> ExtractionResult:
        from google.genai import types as gtypes

        doc_part = gtypes.Part.from_bytes(data=content, mime_type=mime)
        contents = cast(
            "gtypes.ContentListUnion",
            [doc_part, "Извлеки реквизиты документа в JSON по схеме."],
        )
        async with self._rpm:
            response = await self._client.aio.models.generate_content(
                model=self._model,
                contents=contents,
                config=gtypes.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT_RU,
                    response_mime_type="application/json",
                    response_schema=EXTRACTION_SCHEMA,
                    temperature=0.0,
                ),
            )
        raw_text = response.text or ""
        try:
            payload = json.loads(raw_text)
        except json.JSONDecodeError as e:
            log.warning("gemini.invalid_json", error=str(e), text=raw_text[:200])
            return ExtractionResult(
                doc_type=DocTypeCode.OTHER,
                confidence=0.0,
                notes="invalid JSON from model",
                raw={"_raw_text": raw_text},
            )
        return _payload_to_result(payload)


def _payload_to_result(p: dict[str, Any]) -> ExtractionResult:
    def _decimal(v: Any) -> Decimal | None:
        if v is None:
            return None
        try:
            return Decimal(str(v))
        except InvalidOperation:
            return None

    def _date(v: Any) -> date | None:
        if not v:
            return None
        try:
            return date.fromisoformat(str(v))
        except ValueError:
            return None

    return ExtractionResult(
        doc_type=DocTypeCode(p.get("doc_type", "OTHER")),
        doc_number=p.get("doc_number"),
        doc_date=_date(p.get("doc_date")),
        counterparty_unp=p.get("counterparty_unp"),
        counterparty_name=p.get("counterparty_name"),
        own_unp=p.get("own_unp"),
        direction=Direction(p.get("direction", "UNKNOWN")),
        currency=Currency(p["currency"]) if p.get("currency") else None,
        total_amount=_decimal(p.get("total_amount")),
        vat_amount=_decimal(p.get("vat_amount")),
        confidence=float(p.get("confidence", 0.0)),
        notes=p.get("notes") or "",
        raw=p,
    )
