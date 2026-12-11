"""Contract tests for the deterministic keyword baseline (WG-007).

Rules are frozen from the taxonomy and the train split only; these tests pin
single intents, unknown text, conflicts, explicit negation, word boundaries,
determinism, and the no-probability rule-result shape.
"""

import dataclasses

import pytest

from windup_gate.baselines import (
    KEYWORD_VERSION,
    KeywordResult,
    classify_keyword,
)


def test_single_intents_return_expected_label_with_rule_ids():
    cases = [
        ("Przetłumacz wiadomość na angielski", "translate"),
        ("Streść ten artykuł", "summarize"),
        ("Jaki to język?", "detect_language"),
        ("Napraw funkcję, która zwraca zły wynik", "code_help"),
        ("Jaka jest pogoda jutro?", "other"),
    ]
    for text, expected in cases:
        result = classify_keyword(text)
        assert result.label == expected, text
        assert result.version == KEYWORD_VERSION
        if expected == "other":
            assert result.matched_rule_ids == ()
        else:
            assert len(result.matched_rule_ids) >= 1, text


def test_unknown_text_is_other_without_rules():
    result = classify_keyword("qxzvjk 987654321")
    assert result.label == "other"
    assert result.matched_rule_ids == ()


def test_empty_and_blank_text_is_other():
    for text in ("", "   ", "\n\t "):
        result = classify_keyword(text)
        assert result.label == "other"
        assert result.matched_rule_ids == ()


def test_conflicting_tasks_give_other_with_both_rule_sets():
    result = classify_keyword("Przetłumacz i streść ten raport")
    assert result.label == "other"
    assert len(result.matched_rule_ids) >= 2


def test_explicit_negation_cancels_the_match():
    assert classify_keyword("Nie tłumacz tego tekstu").label == "other"
    assert classify_keyword("Zamiast tłumaczenia zaproponuj tytuł").label == "other"


def test_casefold_and_word_boundaries():
    assert classify_keyword("PRZETŁUMACZ TEN TEKST").label == "translate"
    # "atest" contains the letters of "test" but is not the word "test".
    assert classify_keyword("To jest atest produktu").label == "other"


def test_result_is_deterministic_and_frozen():
    first = classify_keyword("Streść raport w głównych punktach")
    second = classify_keyword("Streść raport w głównych punktach")
    assert first == second
    assert isinstance(first.matched_rule_ids, tuple)
    with pytest.raises(dataclasses.FrozenInstanceError):
        first.label = "translate"  # type: ignore[misc]


def test_rule_result_carries_no_probability():
    result = classify_keyword("Streść ten artykuł")
    assert isinstance(result, KeywordResult)
    assert set(dataclasses.asdict(result)) == {"label", "matched_rule_ids", "version"}
    assert result.version
