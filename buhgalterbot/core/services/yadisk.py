from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import structlog

log = structlog.get_logger("yadisk")


@dataclass(frozen=True)
class FileInfo:
    path: str
    size: int
    mime_type: str
    modified: datetime


class YadiskService:
    """Async facade over yadisk-async REST API.

    All methods are idempotent where possible. Client errors are raised as-is;
    the caller (worker) catches and handles them (see spec section 6.9).
    """

    def __init__(self, token: str, base_path: str) -> None:
        import yadisk_async.yadisk as _ya
        self._token = token
        self._base = base_path.rstrip("/")
        self._client = _ya.YaDisk(token=token)

    @property
    def base(self) -> str:
        return self._base

    async def check_token(self) -> bool:
        return bool(await self._client.check_token())

    async def ensure_dir(self, remote_path: str) -> None:
        parts = remote_path.strip("/").split("/")
        cur = ""
        for p in parts:
            cur = f"{cur}/{p}" if cur else f"/{p}"
            try:
                if not await self._client.exists(cur):
                    await self._client.mkdir(cur)
            except Exception as e:
                if "exists" not in str(e).lower():
                    raise

    async def upload(
        self, local_path: Path, remote_path: str, *, overwrite: bool = False,
    ) -> None:
        await self.ensure_dir(_dirname(remote_path))
        await self._client.upload(str(local_path), remote_path, overwrite=overwrite)

    async def download(self, remote_path: str, local_path: Path) -> None:
        await self._client.download(remote_path, str(local_path))

    async def stream(self, remote_path: str) -> AsyncIterator[bytes]:
        # yadisk-async exposes get_download_link; we then GET it via aiohttp.
        # Simpler: use download() to a temp file. But spec wants streaming for ZIP.
        # Implementation: use the async download_url + aiohttp.
        link_obj = await self._client.get_download_link(remote_path)
        url = link_obj if isinstance(link_obj, str) else link_obj.href
        import aiohttp
        async with aiohttp.ClientSession() as sess, sess.get(url) as resp:
            resp.raise_for_status()
            async for chunk in resp.content.iter_chunked(64 * 1024):
                yield chunk

    async def move(self, src: str, dst: str) -> None:
        await self.ensure_dir(_dirname(dst))
        await self._client.move(src, dst)

    async def remove(self, path: str) -> None:
        await self._client.remove(path, permanently=False)

    async def exists(self, path: str) -> bool:
        return bool(await self._client.exists(path))

    async def publish(self, path: str) -> str:
        await self._client.publish(path)
        meta = await self._client.get_meta(path)
        url = getattr(meta, "public_url", None)
        if not url:
            raise RuntimeError(f"publish() returned no public_url for {path}")
        return str(url)

    async def unpublish(self, path: str) -> None:
        await self._client.unpublish(path)

    async def info(self, path: str) -> FileInfo:
        meta = await self._client.get_meta(path)
        modified = getattr(meta, "modified", None)
        if isinstance(modified, str):
            modified = datetime.fromisoformat(modified.replace("Z", "+00:00"))
        return FileInfo(
            path=str(getattr(meta, "path", path)),
            size=int(getattr(meta, "size", 0) or 0),
            mime_type=str(getattr(meta, "mime_type", None) or "application/octet-stream"),
            modified=modified or datetime.fromtimestamp(0),
        )

    async def disk_info(self) -> tuple[int, int]:
        info = await self._client.get_disk_info()
        return int(info.total_space or 0), int(info.used_space or 0)

    async def close(self) -> None:
        await self._client.close()


def _dirname(path: str) -> str:
    return "/".join(path.rstrip("/").split("/")[:-1]) or "/"
