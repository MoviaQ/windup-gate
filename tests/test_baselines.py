import re

import pytest

from windup_gate.baselines import KEYWORD_RULES_LABELS, RULES_VERSION, KeywordRule, classify


@pytest.mark.parametrize(
    "text,label",
    [
        ("Przetłumacz wiadomość na angielski", "translate"),
        ("Streść ten artykuł w trzech zdaniach", "summarize"),
        ("W jakim języku napisano tę wiadomość?", "detect_language"),
        ("Wytłumacz błąd w funkcji Pythona", "code_help"),
    ],
)
def test_single_intents_return_one_label(text, label):
    result = classify(text)
    assert result.label == label
    assert result.reason == "single_intent"
    assert result.matches
    assert {match.label for match in result.matches} == {label}


def test_result_has_rules_version_and_taxonomy_label():
    result = classify("Przetłumacz ten list")
    assert result.rules_version == RULES_VERSION == "keyword-rules-v4"
    assert result.label in KEYWORD_RULES_LABELS


@pytest.mark.parametrize("text", ["", "   ", "qxzvjk 987654321"])
def test_empty_or_unknown_text_is_other(text):
    result = classify(text)
    assert result.label == "other"
    assert result.reason == "no_match"
    assert result.matches == ()


def test_several_tasks_are_a_conflict():
    result = classify("Przetłumacz raport i streść go")
    assert result.label == "other"
    assert result.reason == "conflict"
    assert {match.rule_id for match in result.matches} >= {
        "translate.request",
        "summarize.verb",
    }


def test_adjacent_negation_drops_a_translation_request():
    result = classify("Nie tłumacz tekstu, tylko wymyśl tytuł")
    assert result.label == "other"
    assert result.reason == "negated_match"
    assert any(match.rule_id == "translate.request" and match.negated for match in result.matches)


@pytest.mark.parametrize(
    "text",
    [
        "Nie — tłumacz tekstu",
        "Nie „tłumacz” tekstu",
        "Nie / tłumacz tekstu",
        "Nie/tłumacz tekstu",
        "Nie (tłumacz) tekstu",
        "Zamiast — tłumaczenia zaproponuj tytuł",
    ],
)
def test_negation_survives_punctuation_before_match(text):
    result = classify(text)
    assert result.label == "other"
    assert result.reason == "negated_match"
    assert any(match.negated for match in result.matches)


def test_punctuation_without_negation_keeps_match():
    result = classify("— „tłumacz” tekstu")
    assert result.label == "translate"
    assert result.reason == "single_intent"


@pytest.mark.parametrize(
    ("text", "label"),
    [
        ("Przetłumacz opis błędu na polski", "translate"),
        ("Zrób polskie tłumaczenie opisu błędu", "translate"),
        ("Przetłumacz kod na angielski", "translate"),
        ("Przetłumacz opis testu", "translate"),
        ("Przetłumacz opis testowania", "translate"),
        ("Streść opis błędu", "summarize"),
        ("Streść wyniki testów", "summarize"),
        ("Streść opis programowania", "summarize"),
        ("Przetłumacz zasady programowania", "translate"),
        ("Przetłumacz ten kod, ale nie naprawiaj błędu", "translate"),
    ],
)
def test_task_verb_with_code_help_object_noun_is_not_a_conflict(text, label):
    result = classify(text)
    assert result.label == label
    assert result.reason == "single_intent"


@pytest.mark.parametrize(
    "text",
    [
        "Przetłumacz kod i napraw błąd",
        "Przetłumacz i testuj ten kod",
        "Przetłumacz ten tekst i programuj",
    ],
)
def test_task_verb_with_code_help_action_stays_a_conflict(text):
    result = classify(text)
    assert result.label == "other"
    assert result.reason == "conflict"


def test_code_help_object_noun_without_task_stays_code_help():
    result = classify("Opis błędu w kodzie")
    assert result.label == "code_help"
    assert result.reason == "single_intent"


def test_zamiast_marks_a_negated_task():
    result = classify("Zamiast tłumaczenia zaproponuj tytuł")
    assert result.label == "other"
    assert result.reason == "negated_match"


def test_negated_task_does_not_hide_a_second_task():
    result = classify("Nie tłumacz raportu, tylko go streść")
    assert result.label == "summarize"
    assert result.reason == "single_intent"


def test_case_and_word_boundaries():
    assert classify("PRZETŁUMACZ TEN LIST").label == "translate"
    assert classify("nietłumacz").label == "other"
    assert classify("Xkod").label == "other"


@pytest.mark.parametrize(
    "text",
    [
        "Przeczytaj kodeks cywilny",
        "Spisz testament dziadka",
        "Ten kolor jest bardzo blady",
        "Urządź pokój w stylu rustykalnym",
    ],
)
def test_short_stems_do_not_match_unrelated_prefix_words(text):
    result = classify(text)
    assert result.label == "other"
    assert result.reason == "no_match"


def test_code_encoding_derivation_still_matches_code_help():
    assert classify("Wyjaśnij kodowanie znaków").label == "code_help"


def test_language_target_after_na_is_not_detection():
    result = classify("Przetłumacz ogłoszenie na język angielski")
    assert result.label == "translate"
    assert result.reason == "single_intent"


def test_rule_outside_taxonomy_falls_back_to_other(monkeypatch):
    rule = KeywordRule("test.invented", "invented", re.compile(r"(?<!\w)wynalazek\w*"))
    monkeypatch.setattr("windup_gate.baselines.RULES", (rule,))
    result = classify("wynalazek")
    assert result.label == "other"
    assert result.reason == "unknown_label"


def test_classification_is_deterministic():
    text = "Przetłumacz raport i streść go"
    first = classify(text)
    second = classify(text)
    assert first == second
    assert first.matches == second.matches
