"""Deterministic keyword rules used as a comparison baseline, not as a model.

The rules are hand-written heuristics over the five v1 Polish intent labels.
They return a label, not a probability: a matched word is not calibrated
confidence and it does not mean that Gate can execute the task.
"""

import re
from dataclasses import dataclass

from windup_gate.data import normalized_text

RULES_VERSION = "keyword-rules-v3"
KEYWORD_RULES_LABELS = frozenset(
    {"code_help", "detect_language", "other", "summarize", "translate"}
)

# Only adjacent markers count. This handles "nie tłumacz" and "zamiast
# tłumaczenia"; it does not model Polish negation in general.
NEGATION_MARKERS = frozenset({"nie", "zamiast", "bez"})

_PUNCTUATION = ".,;:!?()[]{}\"'„”…—–-"


@dataclass(frozen=True)
class KeywordRule:
    rule_id: str
    label: str
    pattern: re.Pattern[str]


@dataclass(frozen=True)
class RuleMatch:
    rule_id: str
    label: str
    text: str
    negated: bool


@dataclass(frozen=True)
class RuleResult:
    label: str
    matches: tuple[RuleMatch, ...]
    reason: str
    rules_version: str = RULES_VERSION


def _compile(*stems: str) -> re.Pattern[str]:
    # Match from a word start and allow suffixes ("przetłumacz", "przetłumaczy").
    alternatives = "|".join(re.escape(stem) for stem in stems)
    return re.compile(rf"(?<!\w)(?:{alternatives})\w*")


def _compile_patterns(*patterns: str) -> re.Pattern[str]:
    alternatives = "|".join(patterns)
    return re.compile(rf"(?<!\w)(?:{alternatives})(?!\w)")


RULES: tuple[KeywordRule, ...] = (
    KeywordRule(
        "translate.request",
        "translate",
        _compile("przetłumacz", "przełoż", "przełóż", "tłumacz"),
    ),
    KeywordRule("translate.noun", "translate", _compile("tłumaczen")),
    KeywordRule(
        "summarize.verb",
        "summarize",
        _compile("streść", "streszcz", "podsumuj", "skróc", "skroc", "skróć", "wyciągnij"),
    ),
    KeywordRule("summarize.noun", "summarize", _compile("podsumowan", "skrót")),
    KeywordRule(
        "summarize.key_points",
        "summarize",
        _compile(
            "główne punkty",
            "najważniejsze punkty",
            "kluczowe informacje",
            "najważniejsze informacje",
        ),
    ),
    KeywordRule("detect_language.language_noun", "detect_language", _compile("język", "jezyk")),
    KeywordRule(
        "detect_language.language_adverb",
        "detect_language",
        _compile(
            "polsku",
            "czesku",
            "angielsku",
            "niemiecku",
            "francusku",
            "hiszpańsku",
            "japońsku",
        ),
    ),
    KeywordRule(
        "code_help.code_noun",
        "code_help",
        _compile_patterns(
            r"kod(?:u|zie|em|owi|y|ów|ow|ach|ami|om)?",
            r"program\w*",
            r"funkcj\w*",
            r"implementacj\w*",
            r"pętl\w*",
            r"petl\w*",
            r"zmienn\w*",
        ),
    ),
    KeywordRule(
        "code_help.error",
        "code_help",
        _compile_patterns(
            r"błąd",
            r"blad",
            r"błęd(?:u|em|y|ów|ow|ach|ami|om|zie|n\w*)",
            r"bled(?:u|em|y|ów|ow|ach|ami|om|zie|n\w*)",
        ),
    ),
    KeywordRule("code_help.exception", "code_help", _compile("wyjątk", "wyjatk")),
    KeywordRule("code_help.debug", "code_help", _compile("debug", "refaktor", "napraw")),
    KeywordRule(
        "code_help.tests",
        "code_help",
        _compile_patterns(
            r"test(?:u|em|owi|y|ów|ow|ach|ami|om|ow\w*|uj\w*)?",
            r"te[sś]cie",
        ),
    ),
    KeywordRule(
        "code_help.language",
        "code_help",
        _compile_patterns(
            r"python(?:a|ie|em|owi)?",
            r"javascript(?:u|cie|em)?",
            r"typescript(?:u|cie|em)?",
            r"jav(?:a|y|ie|ę|e|ą)",
            r"kotlin(?:a|ie|em)?",
            r"golang(?:u|iem)?",
            r"rust(?:a|cie|em)?",
        ),
    ),
)


def previous_token(text: str, start: int) -> str:
    prefix = text[:start].rstrip()
    if not prefix:
        return ""
    return prefix.rsplit(maxsplit=1)[-1].strip(_PUNCTUATION)


def _find_matches(text: str, rule: KeywordRule) -> list[RuleMatch]:
    matches: list[RuleMatch] = []
    for match in rule.pattern.finditer(text):
        # "na język angielski" names a translation target, not detection.
        if rule.rule_id == "detect_language.language_noun":
            if previous_token(text, match.start()) == "na":
                continue
        matches.append(
            RuleMatch(
                rule_id=rule.rule_id,
                label=rule.label,
                text=match.group(0),
                negated=previous_token(text, match.start()) in NEGATION_MARKERS,
            )
        )
    return matches


def classify(text: str) -> RuleResult:
    """Return one v1 label plus the rules that produced it.

    Empty or unrecognized text gives ``other``. Adjacent negation drops a
    match. Matches pointing to more than one task also give ``other``.
    """

    normalized = normalized_text(text)
    matches = tuple(match for rule in RULES for match in _find_matches(normalized, rule))
    if not matches:
        return RuleResult(label="other", matches=matches, reason="no_match")

    labels = {match.label for match in matches if not match.negated}
    if not labels:
        return RuleResult(label="other", matches=matches, reason="negated_match")
    if len(labels) > 1:
        return RuleResult(label="other", matches=matches, reason="conflict")

    label = labels.pop()
    if label not in KEYWORD_RULES_LABELS:
        return RuleResult(label="other", matches=matches, reason="unknown_label")
    return RuleResult(label=label, matches=matches, reason="single_intent")
