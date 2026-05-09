from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from buhgalterbot.core.domain.enums import DocTypeCode
from buhgalterbot.core.domain.extraction import ExtractionResult
from buhgalterbot.core.services.extractor import ExtractorService


@pytest.fixture
def gemini():
    g = SimpleNamespace()
    g.extract = AsyncMock(
        return_value=ExtractionResult(doc_type=DocTypeCode.TTN1, confidence=0.9)
    )
    return g


async def test_xml_uses_escf_parser_and_skips_gemini(gemini, tmp_path: Path):
    src = Path(__file__).parents[1] / "fixtures" / "escf_sample.xml"
    xml = tmp_path / "x.xml"
    xml.write_bytes(src.read_bytes())
    svc = ExtractorService(gemini)
    r = await svc.extract(file_path=xml, mime="text/xml", own_unp="100000001")
    assert r.confidence == 1.0
    gemini.extract.assert_not_awaited()


async def test_pdf_routes_to_gemini(gemini, tmp_path: Path):
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    svc = ExtractorService(gemini)
    r = await svc.extract(file_path=pdf, mime="application/pdf", own_unp="100000001")
    assert r.doc_type == DocTypeCode.TTN1
    gemini.extract.assert_awaited_once()


async def test_image_routes_to_gemini(gemini, tmp_path: Path):
    img = tmp_path / "x.jpg"
    img.write_bytes(b"\xff\xd8\xff\xe0")
    svc = ExtractorService(gemini)
    await svc.extract(file_path=img, mime="image/jpeg", own_unp=None)
    gemini.extract.assert_awaited_once()


async def test_unsupported_returns_other(gemini, tmp_path: Path):
    f = tmp_path / "f.zip"
    f.write_bytes(b"")
    svc = ExtractorService(gemini)
    r = await svc.extract(file_path=f, mime="application/zip", own_unp=None)
    assert r.doc_type == DocTypeCode.OTHER
    gemini.extract.assert_not_awaited()


async def test_xml_falls_back_to_gemini_when_escf_invalid(gemini, tmp_path: Path):
    bad = tmp_path / "bad.xml"
    bad.write_bytes(b"<not-an-issuance/>")
    svc = ExtractorService(gemini)
    await svc.extract(file_path=bad, mime="text/xml", own_unp=None)
    gemini.extract.assert_awaited_once()
