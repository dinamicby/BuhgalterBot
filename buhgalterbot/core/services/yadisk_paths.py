from __future__ import annotations

import re
from datetime import date

_FORBID = re.compile(r'[/\\:\*\?"<>|]')


def sanitize_filename(name: str) -> str:
    cleaned = _FORBID.sub("_", name)
    cleaned = cleaned.strip().lstrip(".") or "file"
    return cleaned[:200]


def unprocessed_path(
    base: str, slug: str, period: date, doc_id: int, original: str,
) -> str:
    return f"{base}/{slug}/{period:%Y-%m}/_unprocessed/{doc_id}__{sanitize_filename(original)}"


def final_path(
    base: str,
    slug: str,
    period: date,
    doc_type_code: str,
    doc_id: int,
    doc_number: str | None,
    doc_date: date | None,
    counterparty: str | None,
    ext: str,
) -> str:
    parts = [str(doc_id)]
    if doc_number:
        parts.append(sanitize_filename(doc_number))
    if doc_date:
        parts.append(doc_date.isoformat())
    if counterparty:
        parts.append(sanitize_filename(counterparty)[:60])
    name = "__".join(parts) + ext
    return f"{base}/{slug}/{period:%Y-%m}/{doc_type_code}/{name}"


def manual_path(
    base: str, slug: str, period: date, doc_id: int, original: str,
) -> str:
    return f"{base}/{slug}/{period:%Y-%m}/_manual/{doc_id}__{sanitize_filename(original)}"
