import hashlib
import json
from pathlib import Path

import pytest

from windup_gate.tools import (
    SelectorSettings,
    ToolSelector,
    evaluate_selection,
    load_catalog,
    load_queries,
    read_catalog,
    select_threshold,
    validate_query_separation,
    whole_catalog_baseline,
)

DATA = Path(__file__).resolve().parents[1] / "data" / "tool_catalog"
CATALOG = DATA / "catalog.json"


def test_catalog_has_unique_known_tools():
    tools = load_catalog(CATALOG)
    assert len(tools) == 8
    assert len({tool.id for tool in tools}) == len(tools)
    assert all(tool.keywords and tool.description for tool in tools)


def test_query_files_load_and_reference_catalog_tools():
    tools = load_catalog(CATALOG)
    validation = load_queries(DATA / "validation.jsonl", tools, split="validation")
    test = load_queries(DATA / "test.jsonl", tools, split="test")
    assert len(validation) == 12
    assert len(test) == 13
    assert {query.split for query in validation} == {"validation"}
    assert any(not query.needed for query in validation)
    assert any(not query.needed for query in test)
    assert any(len(query.needed) > 1 for query in test)
    validate_query_separation(("validation", validation), ("test", test))


def test_selector_returns_single_and_multiple_candidates():
    selector = ToolSelector(load_catalog(CATALOG), threshold=1.0)
    single = selector.select("Przetłumacz ten mail na angielski")
    assert [candidate.tool_id for candidate in single.candidates] == ["translate_text"]
    both = selector.select("Przetłumacz umowę i streść najważniejsze punkty")
    assert {candidate.tool_id for candidate in both.candidates} == {
        "translate_text",
        "summarize_text",
    }
    assert not both.abstained
    assert all(candidate.matched_keywords for candidate in both.candidates)


def test_selector_rejects_zero_threshold_and_zero_k():
    tools = load_catalog(CATALOG)
    with pytest.raises(ValueError):
        ToolSelector(tools, threshold=0)
    with pytest.raises(ValueError):
        ToolSelector(tools, threshold=1.0).select("test", max_candidates=0)
    queries = load_queries(DATA / "validation.jsonl", tools, split="validation")
    with pytest.raises(ValueError):
        evaluate_selection(ToolSelector(tools, threshold=1.0), queries, k=0)
    with pytest.raises(ValueError):
        select_threshold(tools, queries, threshold_values=())


def test_query_separation_rejects_cross_split_duplicate():
    tools = load_catalog(CATALOG)
    validation = load_queries(DATA / "validation.jsonl", tools, split="validation")
    duplicate = validation[0]
    with pytest.raises(ValueError, match="across splits"):
        validate_query_separation(
            ("validation", validation),
            (
                "test",
                (
                    type(duplicate)(
                        duplicate.id + "-copy", duplicate.text, duplicate.needed, "x", "test"
                    ),
                ),
            ),
        )


def test_selector_abstains_when_nothing_matches():
    selector = ToolSelector(load_catalog(CATALOG), threshold=1.0)
    result = selector.select("Jaka jest pogoda w weekend?")
    assert result.abstained
    assert result.candidates == ()
    assert result.reason == "no_matching_tool"
    assert result.request == "Jaka jest pogoda w weekend?"


def test_selector_avoids_short_prefix_false_positives_and_respects_negation():
    selector = ToolSelector(load_catalog(CATALOG), threshold=1.0)
    assert selector.select("Sprawdź testament dziadka").abstained
    assert selector.select("Nie tłumacz tego maila").abstained
    assert selector.select("Ten kolor jest bardzo blady").abstained


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Napisz testowanie dla tej funkcji", "write_tests"),
        ("Przetestuj albo napisz testujacy przypadek", "write_tests"),
        ("Sformatuj tego JSON-a", "format_json"),
    ],
)
def test_selector_handles_explicit_inflected_short_forms(text, expected):
    selector = ToolSelector(load_catalog(CATALOG), threshold=1.0)
    selection = selector.select(text)
    assert expected in {candidate.tool_id for candidate in selection.candidates}


def test_selector_is_deterministic_and_limits_candidates():
    selector = ToolSelector(load_catalog(CATALOG), threshold=0.5, max_candidates=2)
    first = selector.select("Przetłumacz i streść raport oraz wyślij go mailem")
    second = selector.select("Przetłumacz i streść raport oraz wyślij go mailem")
    assert first == second
    assert len(first.candidates) <= 2


def test_evaluation_reports_recall_and_context_cost():
    tools = load_catalog(CATALOG)
    queries = load_queries(DATA / "validation.jsonl", tools, split="validation")
    selector = ToolSelector(tools, threshold=1.0)
    metrics = evaluate_selection(selector, queries)
    assert metrics["exact_match_rate"] == 1.0
    assert metrics["recall_at_k"] == 1.0
    assert metrics["completeness_rate"] == 1.0
    assert metrics["no_match_accuracy"] == 1.0
    assert 0 <= metrics["context_ratio"] < 1
    assert metrics["average_context_chars"] < metrics["full_catalog_chars"]
    assert metrics["errors"] == []


def test_test_split_exposes_hard_paraphrase():
    tools = load_catalog(CATALOG)
    queries = load_queries(DATA / "test.jsonl", tools, split="test")
    selector = ToolSelector(tools, threshold=1.0)
    metrics = evaluate_selection(selector, queries)
    assert metrics["exact_match_rate"] < 1
    assert any(error["id"] == "tool-test-13" for error in metrics["errors"])


def test_threshold_selection_chooses_a_valid_threshold():
    tools = load_catalog(CATALOG)
    queries = load_queries(DATA / "validation.jsonl", tools, split="validation")
    result = select_threshold(tools, queries)
    assert result["selected"]["threshold"] in {0.5, 1.0, 1.5, 2.0, 2.5, 3.0}
    assert result["selected"]["metrics"]["exact_match_rate"] >= 0.0
    assert len(result["candidates"]) == 6


def test_whole_catalog_baseline_costs_full_context():
    tools = load_catalog(CATALOG)
    queries = load_queries(DATA / "validation.jsonl", tools, split="validation")
    baseline = whole_catalog_baseline(queries, tools)
    assert baseline["average_candidates"] == 8.0
    assert baseline["context_ratio"] == 1.0
    assert baseline["no_match_accuracy"] == 0.0


def test_unknown_tool_in_query_is_rejected(tmp_path):
    tools = load_catalog(CATALOG)
    path = tmp_path / "bad.jsonl"
    path.write_text(
        json.dumps({"id": "x", "text": "test", "needed": ["invented"], "source": "test"}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="unknown tools"):
        load_queries(path, tools, split="validation")


def test_invalid_catalog_is_rejected(tmp_path):
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps({"tools": [{"id": "x"}]}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_catalog(path)


@pytest.mark.parametrize(
    "kwargs,match",
    [
        ({"threshold": 0.0}, "threshold"),
        ({"threshold": float("nan")}, "threshold"),
        ({"threshold": float("inf")}, "threshold"),
        ({"threshold": True}, "threshold"),
        ({"threshold": "1"}, "threshold"),
        ({"threshold": 10**400}, "threshold"),
        ({"max_candidates": 0}, "max_candidates"),
        ({"max_candidates": True}, "max_candidates"),
        ({"max_candidates": 1.5}, "max_candidates"),
    ],
)
def test_selector_settings_reject_invalid_values(kwargs, match):
    with pytest.raises(ValueError, match=match):
        SelectorSettings(**kwargs)
    tools = load_catalog(DATA / "catalog.json")
    with pytest.raises(ValueError, match=match):
        ToolSelector(tools, **kwargs)


@pytest.mark.parametrize(
    "max_candidates",
    [0, -1, True, 1.5, float("nan"), float("inf"), "3"],
)
def test_selector_select_rejects_invalid_max_candidates(max_candidates):
    tools = load_catalog(CATALOG)
    selector = ToolSelector(tools)
    with pytest.raises(ValueError, match="max_candidates"):
        selector.select("Przetłumacz ten mail", max_candidates=max_candidates)


@pytest.mark.parametrize("k", [0, -1, True, 1.5, float("nan"), float("inf"), "3"])
def test_selection_evaluators_reject_invalid_k(k):
    tools = load_catalog(CATALOG)
    queries = load_queries(DATA / "validation.jsonl", tools, split="validation")
    selector = ToolSelector(tools)
    with pytest.raises(ValueError, match="k"):
        evaluate_selection(selector, queries, k=k)
    with pytest.raises(ValueError, match="k"):
        select_threshold(tools, queries, k=k)


def test_selector_settings_normalize_threshold_to_float():
    settings = SelectorSettings(threshold=1, max_candidates=2)
    assert settings.threshold == 1.0
    assert isinstance(settings.threshold, float)


def test_read_catalog_hashes_the_parsed_bytes():
    path = DATA / "catalog.json"
    catalog = read_catalog(path)
    assert catalog.tools == load_catalog(path)
    assert catalog.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
