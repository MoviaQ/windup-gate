"""Deterministic keyword rules: an evaluation baseline and the source of ``router.py``.

The rules are hand-written heuristics over the five v1 Polish intent labels.
They return a label, not a probability: a matched word is not calibrated
confidence and it does not mean that Gate can execute the task.
"""

import re
from dataclasses import dataclass
from typing import Literal

from windup_gate.text import NEGATION_MARKERS, normalized_text, previous_token
from windup_gate.types import LEGACY_V1_LABELS

RULES_VERSION = "keyword-rules-v4"
KEYWORD_RULES_LABELS = frozenset(LEGACY_V1_LABELS)

_OBJECT_CONTEXT_LABELS = frozenset({"translate", "summarize"})
_CODE_HELP_OBJECT_RULES = frozenset(
    {
        "code_help.code_noun",
        "code_help.error",
        "code_help.exception",
        "code_help.tests",
        "code_help.language",
    }
)

RuleReason = Literal["single_intent", "no_match", "negated_match", "conflict", "unknown_label"]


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
    reason: RuleReason
    rules_version: str = RULES_VERSION


def _words(*patterns: str) -> re.Pattern[str]:
    alternatives = "|".join(patterns)
    return re.compile(rf"(?<!\w)(?:{alternatives})(?!\w)")


RULES: tuple[KeywordRule, ...] = (
    KeywordRule(
        "translate.request",
        "translate",
        _words(r"przetłumacz\w*", r"przełoż\w*", r"przełóż\w*", r"tłumacz\w*"),
    ),
    KeywordRule("translate.noun", "translate", _words(r"tłumaczen\w*")),
    KeywordRule(
        "summarize.verb",
        "summarize",
        _words(
            r"streść\w*",
            r"streszcz\w*",
            r"podsumuj\w*",
            r"skróc\w*",
            r"skroc\w*",
            r"skróć\w*",
            r"wyciągnij\w*",
        ),
    ),
    KeywordRule("summarize.noun", "summarize", _words(r"podsumowan\w*", r"skrót\w*")),
    KeywordRule(
        "summarize.key_points",
        "summarize",
        _words(
            r"główne punkty\w*",
            r"najważniejsze punkty\w*",
            r"kluczowe informacje\w*",
            r"najważniejsze informacje\w*",
        ),
    ),
    KeywordRule(
        "detect_language.language_noun", "detect_language", _words(r"język\w*", r"jezyk\w*")
    ),
    KeywordRule(
        "detect_language.language_adverb",
        "detect_language",
        _words(
            r"polsku",
            r"czesku",
            r"angielsku",
            r"niemiecku",
            r"francusku",
            r"hiszpańsku",
            r"japońsku",
        ),
    ),
    KeywordRule(
        "code_help.code_noun",
        "code_help",
        _words(
            r"kod(?:u|zie|em|owi|y|ów|ow|ach|ami|om)?",
            r"kodowan\w*",
            r"program(?:u|owi|em|ie|y|ów|ow|ach|ami|om)?",
            r"programowan\w*",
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
        _words(
            r"błąd",
            r"blad",
            r"błęd(?:u|em|y|ów|ow|ach|ami|om|zie|n\w*)",
            r"bled(?:u|em|y|ów|ow|ach|ami|om|zie|n\w*)",
        ),
    ),
    KeywordRule("code_help.exception", "code_help", _words(r"wyjątk\w*", r"wyjatk\w*")),
    KeywordRule(
        "code_help.debug",
        "code_help",
        _words(r"debug\w*", r"refaktor\w*", r"napraw\w*"),
    ),
    KeywordRule(
        "code_help.tests",
        "code_help",
        _words(
            r"test(?:u|em|owi|y|ów|ow|ach|ami|om)?",
            r"testowan\w*",
            r"te[sś]cie",
        ),
    ),
    KeywordRule("code_help.tests_action", "code_help", _words(r"testuj\w*", r"testow(?!an)\w*")),
    KeywordRule(
        "code_help.program_action", "code_help", _words(r"programuj\w*", r"programow(?!an)\w*")
    ),
    KeywordRule(
        "code_help.language",
        "code_help",
        _words(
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


def _find_matches(text: str, rule: KeywordRule) -> list[RuleMatch]:
    matches: list[RuleMatch] = []
    for match in rule.pattern.finditer(text):
        # "na język angielski" names a translation target, not detection.
        if (
            rule.rule_id == "detect_language.language_noun"
            and previous_token(text, match.start()) == "na"
        ):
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

    active = [match for match in matches if not match.negated]
    if not active:
        return RuleResult(label="other", matches=matches, reason="negated_match")

    labels = {match.label for match in active}
    # Nouns like "kod" or "błędu" name what to translate/summarize, not a second task.
    if (
        len(labels) == 2
        and "code_help" in labels
        and bool(labels & _OBJECT_CONTEXT_LABELS)
        and all(
            match.rule_id in _CODE_HELP_OBJECT_RULES
            for match in active
            if match.label == "code_help"
        )
    ):
        labels.discard("code_help")
    if len(labels) > 1:
        return RuleResult(label="other", matches=matches, reason="conflict")

    label = labels.pop()
    if label not in KEYWORD_RULES_LABELS:
        return RuleResult(label="other", matches=matches, reason="unknown_label")
    return RuleResult(label=label, matches=matches, reason="single_intent")
