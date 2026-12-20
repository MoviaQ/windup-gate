"""Keyword-rule and hybrid routers: contract, conflicts and Policy behaviour."""

from pathlib import Path

import pytest

from windup_gate.baselines import RULES_VERSION
from windup_gate.gate import Gate
from windup_gate.policy import Policy
from windup_gate.router import HybridRouter, KeywordRuleRouter
from windup_gate.types import LEGACY_V1_LABELS, Prediction, Request

SINGLE = "Przetłumacz ten list"
NO_MATCH = "Dzień dobry wszystkim"
CONFLICT = "Przetłumacz i streść ten list"
NEGATED = "Nie tłumacz tego"


class FakeModel:
    def __init__(self, labels: tuple[str, ...] = LEGACY_V1_LABELS):
        self.labels = labels
        self.seen: list[str] = []

    def predict(self, text: str) -> Prediction:
        self.seen.append(text)
        return Prediction("summarize", 0.7, 0.4, "fake-ml", {"summarize": 0.7})


def _hybrid(model: FakeModel) -> HybridRouter:
    return HybridRouter(model, model_version="fake-ml")


def test_rule_match_is_not_reported_as_probability():
    prediction = KeywordRuleRouter().predict(SINGLE)
    assert prediction.label == "translate"
    assert prediction.score_kind == "rule_match"
    assert prediction.model_version == RULES_VERSION
    assert (prediction.score, prediction.margin, prediction.has_features) == (1.0, 1.0, True)
    assert set(prediction.scores) == set(LEGACY_V1_LABELS)


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (NO_MATCH, "no_known_features"),
        (CONFLICT, "unsupported_intent"),
        (NEGATED, "unsupported_intent"),
    ],
)
def test_rule_abstention_is_rejected(text: str, reason: str):
    prediction = KeywordRuleRouter().predict(text)
    assert (prediction.label, prediction.score, prediction.margin) == ("other", 0.0, 0.0)
    assert Policy().rejection_reason(prediction) == reason


@pytest.mark.parametrize("text", [NO_MATCH, CONFLICT, NEGATED])
def test_rule_abstention_stays_rejected_with_permissive_custom_policy(text: str):
    policy = Policy(min_score=0.0, min_margin=0.0, fallback_label="code_help")
    assert policy.rejection_reason(KeywordRuleRouter().predict(text)) is not None


def test_rule_match_passes_the_strictest_thresholds():
    policy = Policy(min_score=1.0, min_margin=1.0)
    assert policy.rejection_reason(KeywordRuleRouter().predict(SINGLE)) is None


def test_gate_with_rules_router_assists_and_falls_back():
    gate = Gate(KeywordRuleRouter())
    assert gate.analyze(Request(SINGLE)).route == "assist"
    assert gate.analyze(Request(NO_MATCH)).route == "fallback"


def test_hybrid_uses_unambiguous_rule_without_calling_model():
    model = FakeModel()
    prediction = _hybrid(model).predict(SINGLE)
    assert (prediction.label, prediction.score_kind) == ("translate", "rule_match")
    assert model.seen == []


@pytest.mark.parametrize("text", [NO_MATCH, CONFLICT])
def test_hybrid_delegates_to_model(text: str):
    model = FakeModel()
    prediction = _hybrid(model).predict(text)
    assert (prediction.label, prediction.score) == ("summarize", 0.7)
    assert prediction.score_kind == "uncalibrated_probability"
    assert model.seen == [text]


def test_hybrid_does_not_let_model_override_a_negation():
    model = FakeModel()
    prediction = _hybrid(model).predict(NEGATED)
    assert Policy().rejection_reason(prediction) == "unsupported_intent"
    assert model.seen == []


def test_hybrid_has_one_model_version_for_both_branches():
    router = _hybrid(FakeModel())
    expected = f"hybrid({RULES_VERSION}+fake-ml)"
    assert router.predict(SINGLE).model_version == expected
    assert router.predict(NO_MATCH).model_version == expected
    assert set(router.labels) == set(LEGACY_V1_LABELS)


def test_hybrid_rejects_model_with_different_labels():
    with pytest.raises(ValueError, match="same labels"):
        _hybrid(FakeModel(("other", "code_search")))


def test_router_module_does_not_import_sklearn():
    source = Path(__file__).resolve().parents[1] / "src" / "windup_gate" / "router.py"
    assert "sklearn" not in source.read_text(encoding="utf-8")
