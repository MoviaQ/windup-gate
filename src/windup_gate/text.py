"""Shared text normalization and adjacent-token utilities."""

import unicodedata

# Only adjacent markers count. This handles "nie tłumacz" and "zamiast
# tłumaczenia"; it does not model Polish negation in general.
NEGATION_MARKERS = frozenset({"nie", "zamiast", "bez"})

_PUNCTUATION = ".,;:!?()[]{}\"'„”…—\u2013-"


def normalized_text(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def previous_token(text: str, start: int) -> str:
    prefix = text[:start].rstrip()
    if not prefix:
        return ""
    return prefix.rsplit(maxsplit=1)[-1].strip(_PUNCTUATION)
