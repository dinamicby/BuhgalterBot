from __future__ import annotations

import re
import unicodedata

OPF_TOKENS = {
    "ооо", "оао", "зао", "одо", "уп", "чуп", "пчуп", "ип", "ао", "лтд", "ltd",
    "тооо", "ктуп", "тчуп",
}

_PUNCT_RE = re.compile(r"[^\w\s]", flags=re.UNICODE)
_WS_RE = re.compile(r"\s+", flags=re.UNICODE)


def normalize_name(s: str) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", s).lower()
    s = _PUNCT_RE.sub(" ", s)
    s = _WS_RE.sub(" ", s).strip()
    if not s:
        return ""
    parts = [p for p in s.split(" ") if p and p not in OPF_TOKENS]
    return " ".join(parts).strip()
