from __future__ import annotations

from pathlib import Path
from typing import Protocol

import structlog

from buhgalterbot.core.domain.enums import DocTypeCode
from buhgalterbot.core.domain.extraction import ExtractionResult
from buhgalterbot.core.services.escf_parser import EscfParseError, EscfXmlParser

log = structlog.get_logger("extractor")


class GeminiLike(Protocol):
    async def extract(self, *, content: bytes, mime: str) -> ExtractionResult: ...


class ExtractorService:
    def __init__(self, gemini: GeminiLike) -> None:
        self._gemini = gemini
        self._escf = EscfXmlParser()

    async def extract(
        self, *, file_path: Path, mime: str, own_unp: str | None,
    ) -> ExtractionResult:
        suffix = file_path.suffix.lower()
        if mime in ("text/xml", "application/xml") or suffix == ".xml":
            raw = file_path.read_bytes()  # noqa: ASYNC240
            try:
                return self._escf.parse(raw, own_unp=own_unp)
            except EscfParseError:
                log.info("escf.fallback_to_gemini", path=str(file_path))
                return await self._gemini.extract(content=raw, mime="text/plain")
        if mime == "application/pdf" or suffix == ".pdf":
            return await self._gemini.extract(
                content=file_path.read_bytes(), mime="application/pdf"  # noqa: ASYNC240
            )
        if mime.startswith("image/"):
            return await self._gemini.extract(
                content=file_path.read_bytes(), mime=mime  # noqa: ASYNC240
            )
        if suffix in (".docx", ".xlsx"):
            text = _office_to_text(file_path)
            return await self._gemini.extract(content=text.encode("utf-8"), mime="text/plain")
        log.warning("extractor.unknown_mime", mime=mime, path=str(file_path))
        return ExtractionResult(
            doc_type=DocTypeCode.OTHER,
            confidence=0.0,
            notes=f"unsupported format: {mime}",
        )


def _office_to_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        from docx import Document as DocxDocument
        d = DocxDocument(str(path))
        return "\n".join(p.text for p in d.paragraphs)
    if suffix == ".xlsx":
        from openpyxl import load_workbook
        wb = load_workbook(str(path), read_only=True, data_only=True)
        out: list[str] = []
        for ws in wb.worksheets:
            out.append(f"# Sheet: {ws.title}")
            for row in ws.iter_rows(values_only=True):
                out.append("\t".join("" if v is None else str(v) for v in row))
        return "\n".join(out)
    return ""
