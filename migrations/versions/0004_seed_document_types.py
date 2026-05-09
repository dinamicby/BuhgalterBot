"""0004_seed_document_types

Revision ID: 0004
Revises: 0003
Create Date: 2026-05-08
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels = None
depends_on = None

DOC_TYPES = [
    ("TTN1",     "ТТН-1",                       "N_A"),  # noqa: RUF001
    ("TN2",      "ТН-2",                        "N_A"),  # noqa: RUF001
    ("ESCF_IN",  "ЭСЧФ входящий",               "IN"),
    ("ESCF_OUT", "ЭСЧФ исходящий",              "OUT"),
    ("AKT_VR",   "Акт выполненных работ",        "N_A"),
    ("INVOICE",  "Счёт-фактура",                "N_A"),
    ("OTHER",    "Прочее",                      "N_A"),
]


def upgrade() -> None:
    rows = [{"code": c, "name_ru": n, "direction": d} for c, n, d in DOC_TYPES]
    table = sa.table(
        "document_types",
        sa.column("code", sa.String),
        sa.column("name_ru", sa.String),
        sa.column("direction", sa.Enum("IN", "OUT", "N_A", name="document_direction")),
    )
    op.bulk_insert(table, rows)


def downgrade() -> None:
    op.execute("DELETE FROM document_types WHERE code IN "
               "('TTN1','TN2','ESCF_IN','ESCF_OUT','AKT_VR','INVOICE','OTHER')")
