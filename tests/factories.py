from __future__ import annotations

import itertools
from datetime import UTC, date, datetime

from buhgalterbot.core.models import (
    Company,
    Counterparty,
    Document,
    User,
    UserCompany,
)

_id_counter = itertools.count(1)


def _next() -> int:
    return next(_id_counter)


def make_company(**overrides: object) -> Company:
    n = _next()
    defaults: dict[str, object] = {
        "slug": f"co_{n}",
        "name": f"ООО Test {n}",
        "unp": f"10000{n:04d}"[-9:],
    }
    defaults.update(overrides)
    return Company(**defaults)


def make_user(**overrides: object) -> User:
    n = _next()
    defaults: dict[str, object] = {
        "telegram_id": 100_000_000 + n,
        "full_name": f"User {n}",
        "status": "active",
    }
    defaults.update(overrides)
    return User(**defaults)


def make_user_company(user: User, company: Company) -> UserCompany:
    return UserCompany(user_id=user.id, company_id=company.id)


def make_counterparty(company: Company, **overrides: object) -> Counterparty:
    n = _next()
    defaults: dict[str, object] = {
        "company_id": company.id,
        "unp": f"19000{n:04d}"[-9:],
        "name": f"Контрагент {n}",
        "name_normalized": f"контрагент {n}",
    }
    defaults.update(overrides)
    return Counterparty(**defaults)


def make_document(
    company: Company, user: User, *, period: date | None = None, **overrides: object
) -> Document:
    n = _next()
    defaults: dict[str, object] = {
        "company_id": company.id,
        "period": period or date(2026, 4, 1),
        "uploaded_by_user_id": user.id,
        "uploaded_at": datetime.now(UTC),
        "tg_file_id": f"BAACAg-{n}",
        "tg_file_unique_id": f"AgAD-{n}",
        "content_sha256": f"{n:064x}",
        "yadisk_path": f"/BuhgalterBot/{company.slug}/2026-04/_unprocessed/{n}.pdf",
        "original_filename": f"doc_{n}.pdf",
        "mime_type": "application/pdf",
        "size_bytes": 12345,
        "extraction_status": "pending",
    }
    defaults.update(overrides)
    return Document(**defaults)
