from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from buhgalterbot.core.services.yadisk import YadiskService


@pytest.fixture
def svc():
    s = YadiskService.__new__(YadiskService)
    s._token = "t"
    s._base = "/BuhgalterBot"
    s._client = SimpleNamespace(
        exists=AsyncMock(return_value=False),
        mkdir=AsyncMock(),
        upload=AsyncMock(),
        download=AsyncMock(),
        move=AsyncMock(),
        remove=AsyncMock(),
        publish=AsyncMock(),
        unpublish=AsyncMock(),
        get_meta=AsyncMock(return_value=SimpleNamespace(
            path="/x", size=10, mime_type="text/plain",
            modified="2026-01-01T00:00:00Z", public_url="https://yadi.sk/x",
        )),
        get_download_link=AsyncMock(return_value="https://example.com/file"),
        check_token=AsyncMock(return_value=True),
        get_disk_info=AsyncMock(return_value=SimpleNamespace(total_space=100, used_space=50)),
        close=AsyncMock(),
    )
    return s


async def test_ensure_dir_creates_recursively(svc):
    svc._client.exists = AsyncMock(side_effect=[False, False, True])
    await svc.ensure_dir("/BuhgalterBot/r/2026-04")
    assert svc._client.mkdir.await_count >= 2


async def test_publish_returns_url(svc):
    url = await svc.publish("/BuhgalterBot/r/x.pdf")
    assert url == "https://yadi.sk/x"


async def test_disk_info_returns_tuple(svc):
    total, used = await svc.disk_info()
    assert (total, used) == (100, 50)


async def test_upload_calls_ensure_dir_then_upload(svc, tmp_path: Path):
    f = tmp_path / "x.bin"
    f.write_bytes(b"data")
    await svc.upload(f, "/BuhgalterBot/r/2026-04/x.bin", overwrite=True)
    svc._client.upload.assert_awaited_once_with(
        str(f), "/BuhgalterBot/r/2026-04/x.bin", overwrite=True
    )


async def test_info_handles_iso_modified(svc):
    fi = await svc.info("/x")
    assert fi.size == 10
    assert fi.mime_type == "text/plain"
    assert fi.modified.year == 2026
