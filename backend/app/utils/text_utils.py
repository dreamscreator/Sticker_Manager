"""Text normalization utilities for OCR and multilingual search."""
from __future__ import annotations

import re
import unicodedata


def normalize_text(text: str | None) -> str:
    """Normalize text: lowercase, strip diacritics, collapse whitespace."""
    if not text:
        return ""
    nfkd = unicodedata.normalize("NFKD", text)
    ascii_ish = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    cleaned = re.sub(r"[^\w\s]", " ", ascii_ish.lower())
    return re.sub(r"\s+", " ", cleaned).strip()
