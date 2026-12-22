"""Shared text normalization and adjacent-token utilities."""

import re
import unicodedata

# Only adjacent markers count. This handles "nie tłumacz" and "zamiast
# tłumaczenia"; it does not model Polish negation in general.
NEGATION_MARKERS = frozenset({"nie", "zamiast", "bez"})

_PREVIOUS_WORD = re.compile(r"(\w+)\W*$")


def normalized_text(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def previous_token(text: str, start: int) -> str:
    match = _PREVIOUS_WORD.search(text[:start])
    return match.group(1) if match else ""
