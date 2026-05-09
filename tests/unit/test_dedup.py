import hashlib
from pathlib import Path

from buhgalterbot.core.services.dedup import sha256_of_file


def test_sha256_of_file(tmp_path: Path):
    p = tmp_path / "x.bin"
    p.write_bytes(b"hello")
    expected = hashlib.sha256(b"hello").hexdigest()
    assert sha256_of_file(p) == expected


def test_sha256_streams_large_file(tmp_path: Path):
    p = tmp_path / "big.bin"
    chunk = b"a" * (1024 * 1024)
    with p.open("wb") as f:
        for _ in range(10):
            f.write(chunk)
    h = hashlib.sha256(chunk * 10).hexdigest()
    assert sha256_of_file(p) == h
