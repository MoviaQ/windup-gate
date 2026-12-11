"""Deterministic keyword baseline for intent classification (WG-007).

Frozen rule set ``keyword-v1`` (2026-10-10): designed from taxonomy v1 and the
``train`` split only, before looking at ``validation`` results. Rules are plain
word-prefix matches, not a calibrated model, so results carry rule IDs and no
probabilities.

How matching works:

- Normalization: Unicode NFKC plus ``casefold``, then word tokenization with
  ``\\w+`` (so matching is case-insensitive and diacritic-preserving).
- Word boundaries: matching is token-based with prefix inflection (``test``
  matches ``testy``), so ``atest`` never matches the ``test`` rule.
- Order and conflicts: every active rule votes for its label. Zero active
  rules, or votes for two or more distinct labels, give ``other``.
- Negation: a deliberately simple window — a keyword is cancelled when
  ``nie`` or ``zamiast`` appears within the two tokens before it
  (``nie tłumacz``, ``zamiast tłumaczenia``). This is not general Polish
  negation handling.
- ``other`` markers: ``odpowied-`` (from taxonomy: translation combined with
  writing a reply is out of scope) votes ``other``, so a translation keyword
  plus ``odpowiedź`` becomes a conflict and yields ``other``.

Known limits (frozen with the rules, not tuned away): ``kodu języka``
matches both ``język`` and ``kod`` and therefore yields ``other``;
nationality adjectives without the word ``język`` (``po polsku``) are not
recognized; prefix matching can over-match rare derivations (``kodowanie``).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

KEYWORD_VERSION = "keyword-v1"

NEGATORS = ("nie", "zamiast")
NEGATION_WINDOW = 2


@dataclass(frozen=True)
class KeywordResult:
    """Rule outcome: a label, the matched rule IDs, and the frozen version."""

    label: str
    matched_rule_ids: tuple[str, ...]
    version: str = KEYWORD_VERSION


@dataclass(frozen=True)
class _Rule:
    id: str
    label: str
    stem: str


def _rule(label: str, stem: str) -> _Rule:
    return _Rule(id=f"{label}:{stem}", label=label, stem=stem)


RULES: tuple[_Rule, ...] = (
    _rule("translate", "przetłumacz"),
    _rule("translate", "tłumacz"),
    _rule("translate", "przełóż"),
    _rule("translate", "przełoż"),
    _rule("summarize", "streść"),
    _rule("summarize", "streszcz"),
    _rule("summarize", "skró"),
    _rule("summarize", "podsum"),
    _rule("summarize", "punkt"),
    _rule("summarize", "główn"),
    _rule("summarize", "zwięz"),
    _rule("summarize", "najważniejsz"),
    _rule("summarize", "wyciągn"),
    _rule("detect_language", "język"),
    _rule("code_help", "błąd"),
    _rule("code_help", "błęd"),
    _rule("code_help", "funkc"),
    _rule("code_help", "test"),
    _rule("code_help", "jednostkow"),
    _rule("code_help", "pętl"),
    _rule("code_help", "program"),
    _rule("code_help", "wyjątk"),
    _rule("code_help", "implementac"),
    _rule("code_help", "napraw"),
    _rule("code_help", "debug"),
    _rule("code_help", "refaktoryz"),
    _rule("code_help", "zrefaktoryz"),
    _rule("code_help", "sql"),
    _rule("code_help", "python"),
    _rule("code_help", "javascript"),
    _rule("code_help", "typescript"),
    _rule("code_help", "kod"),
    _rule("other", "odpowied"),
)

_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


def normalize(text: str) -> str:
    """NFKC + casefold normalization shared by tokenization."""
    return unicodedata.normalize("NFKC", text).casefold()


def classify_keyword(text: str) -> KeywordResult:
    """Classify text with frozen keyword rules; never touches the network."""
    tokens = _TOKEN_RE.findall(normalize(text))
    matched: list[_Rule] = []
    for rule in RULES:
        for index, token in enumerate(tokens):
            if not token.startswith(rule.stem):
                continue
            window = tokens[max(0, index - NEGATION_WINDOW) : index]
            if any(word in NEGATORS for word in window):
                continue
            matched.append(rule)
            break
    labels = {rule.label for rule in matched}
    if len(labels) == 1:
        (label,) = labels
    else:
        label = "other"
    return KeywordResult(label=label, matched_rule_ids=tuple(rule.id for rule in matched))
