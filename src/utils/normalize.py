from __future__ import annotations

import re
import unicodedata


def normalize_text(s: str) -> str:
    """Normalize text for comparison: lowercase, strip, remove punctuation and articles."""
    s = s.strip().lower()
    s = unicodedata.normalize("NFKD", s)
    # Remove common articles
    s = re.sub(r"\b(a|an|the)\b", "", s)
    # Remove punctuation
    s = re.sub(r"[^\w\s]", "", s)
    # Collapse whitespace
    s = re.sub(r"\s+", " ", s).strip()
    return s


def normalize_numeric(s: str) -> float | None:
    """Try to parse a string as a float. Returns None if not numeric."""
    s = s.strip()
    # Remove common formatting: commas, percentage signs, currency symbols
    s = re.sub(r"[,$%]", "", s)
    try:
        return float(s)
    except (ValueError, TypeError):
        return None


def normalize_options(s: str) -> set[str]:
    """Parse a multi-select answer like 'A, B, C' or 'A;B;C' into a normalized set."""
    parts = re.split(r"[,;\s]+", s.strip().lower())
    return {p.strip() for p in parts if p.strip()}
