import json
import math
from typing import Any

import pytest

from windup_gate.gate import Gate
from windup_gate.policy import Policy, context_item_chars
from windup_gate.specialists.base import SpecialistInputError, SpecialistRuntimeError
from windup_gate.types import (
    LEGACY_V1_LABELS,
    ContextItem,
    Decision,
    Prediction,
    Request,
    SpecialistMode,
    SpecialistOutcome,
    serialize_decision,
)


class StubRouter:
    model_version = "stub"

    def __init__(
        self,
        label="translate",
        score=0.9,
        margin=0.6,
        has_features=True,
        *,
        labels: tuple[str, ...] = LEGACY_V1_LABELS,
    ):
        self.labels = labels
        self.result = Prediction(label, score, margin, "fixture", {label: score}, has_features)
        self.calls: list[str] = []

    def predict(self, text: str) -> Prediction:
        self.calls.append(text)
        return self.result


class StubEnrichSpecialist:
    name: str = "code_help"
    mode: SpecialistMode = "enrich"

    def __init__(
        self,
        *,
        items: tuple[ContextItem, ...] | None = None,
        accepted: bool = True,
        reason: str = "context_ready",
        error: Exception | None = None,
        outcome_mode: SpecialistMode = "enrich",
        outcome_specialist: str | None = None,
        outcome_payload: dict[str, Any] | None = None,
    ):
        self.items = (
            (
                ContextItem(
                    kind="file_slice",
                    source="stub-grep",
                    path="src/app.py",
                    start_line=1,
                    end_line=5,
                    content="def main(): pass",
                    score=0.91,
                ),
            )
            if items is None
            else items
        )
        self.accepted = accepted
        self.reason = reason
        self.error = error
        self.outcome_mode: SpecialistMode = outcome_mode
        self.outcome_specialist = outcome_specialist or self.name
        self.outcome_payload = outcome_payload if outcome_payload is not None else {}
        self.calls: list[Request] = []

    def can_handle(self, request: Request) -> str | None:
        if request.workspace is None:
            return "missing_workspace"
        return None

    def run(self, request: Request) -> SpecialistOutcome:
        self.calls.append(request)
        if self.error is not None:
            raise self.error
        return SpecialistOutcome(
            specialist=self.outcome_specialist,
            mode=self.outcome_mode,
            accepted=self.accepted,
            reason=self.reason,
            model_version="stub-enrich-v1",
            payload=self.outcome_payload if self.accepted else {},
            context=self.items if self.accepted else (),
            latency_ms=1.2,
        )


class StubSolveSpecialist:
    name: str = "detect_language"
    mode: SpecialistMode = "solve"

    def __init__(self, payload: dict[str, Any] | None = None):
        self.payload = payload if payload is not None else {"language": "pl"}
        self.calls: list[Request] = []

    def can_handle(self, request: Request) -> str | None:
        return None if request.target_text else "missing_target_text"

    def run(self, request: Request) -> SpecialistOutcome:
        self.calls.append(request)
        return SpecialistOutcome(
            specialist=self.name,
            mode="solve",
            accepted=True,
            reason="solved",
            model_version="stub-solve-v1",
            payload=self.payload,
        )


def test_assist_preserves_original_request_and_does_not_execute_task():
    original = "  Przetłumacz: nie usuwaj niczego!\n  "
    router = StubRouter()
    decision = Gate(router).analyze(Request(original, target_text="Hello"))
    assert decision.route == "assist"
    assert decision.handler == "translate"
    assert decision.request.text == original
    assert decision.request.target_text == "Hello"
    assert decision.completed is False
    assert decision.result is None
    assert decision.context == ()
    assert router.calls == [original]


@pytest.mark.parametrize(
    "text,history,reason",
    [
        ("   ", False, "empty_input"),
        ("x" * 21, False, "input_too_long"),
        ("zrób to samo", True, "history_required"),
    ],
)
def test_invalid_inputs_bypass_router(text, history, reason):
    router = StubRouter()
    decision = Gate(router, Policy(max_chars=20)).analyze(Request(text, requires_history=history))
    assert decision.route == "fallback"
    assert decision.reason == reason
    assert not router.calls


def test_missing_router_is_explicit_fallback():
    result = Gate(None).analyze(Request("Pomóż mi z kodem"))
    assert result.reason == "intent_model_unavailable"
    assert result.route == "fallback"


@pytest.mark.parametrize(
    "label,score,margin,features,reason",
    [
        ("other", 0.99, 0.98, True, "unsupported_intent"),
        ("translate", 0.3, 0.2, True, "low_confidence"),
        ("translate", 0.9, 0.01, True, "ambiguous_intent"),
        ("translate", 0.9, 0.8, False, "no_known_features"),
        ("made_up", 0.99, 0.98, True, "unsupported_intent"),
    ],
)
def test_policy_abstains(label, score, margin, features, reason):
    decision = Gate(StubRouter(label, score, margin, features)).analyze(Request("text"))
    assert decision.route == "fallback"
    assert decision.reason == reason
    assert decision.prediction is not None


def test_policy_supports_custom_taxonomy_and_normalizes_allowlist():
    mutable_labels = {"code_search", "detect_language", "abstain"}
    custom_policy = Policy(fallback_label="abstain", allowed_labels=mutable_labels)
    mutable_labels.add("mutated")
    assert isinstance(custom_policy.allowed_labels, frozenset)
    assert "mutated" not in custom_policy.allowed_labels
    assert isinstance(hash(custom_policy), int)

    router_labels = ("code_search", "detect_language", "abstain")
    accepted = Gate(
        StubRouter("code_search", 0.9, 0.5, labels=router_labels), custom_policy
    ).analyze(Request("find"))
    assert accepted.route == "assist"
    assert accepted.handler == "code_search"

    rejected = Gate(StubRouter("abstain", 0.99, 0.98, labels=router_labels), custom_policy).analyze(
        Request("find")
    )
    assert rejected.route == "fallback"
    assert rejected.reason == "unsupported_intent"

    unknown = Gate(StubRouter("made_up", 0.99, 0.98, labels=router_labels), custom_policy).analyze(
        Request("find")
    )
    assert unknown.route == "fallback"
    assert unknown.reason == "unsupported_intent"


def test_unregistered_handler_routes_to_assist_not_local():
    gate = Gate(StubRouter("detect_language"))
    result = gate.analyze(Request("Jaki to język?", target_text="Bonjour tout le monde"))
    assert result.route == "assist"
    assert result.handler == "detect_language"
    assert result.completed is False
    assert result.result is None


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_score": -1},
        {"min_score": math.nan},
        {"min_score": math.inf},
        {"min_score": True},
        {"min_margin": 1.1},
        {"enrich_min_score": -0.1},
        {"enrich_min_margin": 1.2},
        {"min_score": 0.5, "enrich_min_score": 0.7},
        {"min_margin": 0.1, "enrich_min_margin": 0.2},
        {"max_chars": 0},
        {"max_chars": True},
        {"max_context_chars": 0},
        {"max_context_items": 0},
        {"fallback_label": "   "},
        {"allowed_labels": "other"},
        {"allowed_labels": frozenset()},
        {"allowed_labels": frozenset({""})},
    ],
)
def test_rejects_invalid_policy_configuration(kwargs):
    with pytest.raises(ValueError):
        Policy(**kwargs)


def test_policy_clamps_default_enrich_thresholds_to_solve_thresholds():
    policy = Policy(min_score=0.3, min_margin=0.05)
    assert policy.enrich_min_score == 0.3
    assert policy.enrich_min_margin == 0.05


def test_score_threshold_boundary_is_inclusive():
    result = Gate(StubRouter(score=0.6, margin=0.15)).analyze(Request("text"))
    assert result.route == "assist"


def test_enrich_specialist_success_missing_workspace_and_abstention(tmp_path):
    specialist = StubEnrichSpecialist()
    gate = Gate(StubRouter("code_help"), specialists={"code_help": specialist})

    missing = gate.analyze(Request("Znajdź błąd w funkcji"))
    assert missing.route == "fallback"
    assert missing.reason == "missing_workspace"
    assert missing.handler == "code_help"
    assert missing.completed is False
    assert not specialist.calls

    req = Request("Znajdź błąd w funkcji", workspace=tmp_path, extra={"lang": "py"})
    enriched = gate.analyze(req)
    assert enriched.route == "enrich"
    assert enriched.reason == "context_ready"
    assert enriched.handler == "code_help"
    assert enriched.completed is False
    assert enriched.result is None
    assert len(enriched.context) == 1
    assert enriched.context[0].path == "src/app.py"
    assert specialist.calls == [req]

    abstaining = StubEnrichSpecialist(accepted=False, reason="no_matches")
    abstained = Gate(StubRouter("code_help"), specialists={"code_help": abstaining}).analyze(req)
    assert abstained.route == "fallback"
    assert abstained.reason == "no_matches"
    assert abstained.completed is False
    assert abstained.context == ()


def test_enrich_specialist_errors_empty_context_and_mode_mismatch(tmp_path):
    req = Request("Znajdź błąd", workspace=tmp_path)

    runtime_err = StubEnrichSpecialist(error=SpecialistRuntimeError("grep crashed"))
    decision = Gate(StubRouter("code_help"), specialists={"code_help": runtime_err}).analyze(req)
    assert decision.route == "fallback"
    assert decision.reason == "specialist_unavailable"
    assert decision.handler == "code_help"
    assert decision.error == "grep crashed"

    input_err = StubEnrichSpecialist(error=SpecialistInputError("invalid_workspace"))
    decision = Gate(StubRouter("code_help"), specialists={"code_help": input_err}).analyze(req)
    assert decision.route == "fallback"
    assert decision.reason == "invalid_workspace"
    assert decision.error is None

    empty_ctx = StubEnrichSpecialist(items=())
    decision = Gate(StubRouter("code_help"), specialists={"code_help": empty_ctx}).analyze(req)
    assert decision.route == "fallback"
    assert decision.reason == "specialist_unavailable"
    assert decision.error is not None

    wrong_mode = StubEnrichSpecialist(outcome_mode="solve", items=(), outcome_payload={"ok": True})
    decision = Gate(StubRouter("code_help"), specialists={"code_help": wrong_mode}).analyze(req)
    assert decision.route == "fallback"
    assert decision.reason == "specialist_unavailable"
    assert decision.error is not None and "mode" in decision.error

    wrong_name = StubEnrichSpecialist(outcome_specialist="other_specialist")
    decision = Gate(StubRouter("code_help"), specialists={"code_help": wrong_name}).analyze(req)
    assert decision.route == "fallback"
    assert decision.reason == "specialist_unavailable"
    assert decision.error is not None and "other_specialist" in decision.error

    empty_solve = StubSolveSpecialist(payload={})
    decision = Gate(
        StubRouter("detect_language"), specialists={"detect_language": empty_solve}
    ).analyze(Request("Jaki to język?", target_text="Bonjour"))
    assert decision.route == "fallback"
    assert decision.reason == "specialist_unavailable"
    assert decision.completed is False


def test_enrich_respects_context_budget_limits(tmp_path):
    req = Request("Znajdź błąd", workspace=tmp_path)
    big_item = ContextItem(kind="file_slice", source="stub-grep", content="x" * 51)
    gate = Gate(
        StubRouter("code_help"),
        Policy(max_context_chars=50, max_context_items=2),
        specialists={"code_help": StubEnrichSpecialist(items=(big_item,))},
    )
    too_long = gate.analyze(req)
    assert too_long.route == "fallback"
    assert too_long.reason == "context_budget_exceeded"
    assert too_long.context == ()

    many_items = tuple(
        ContextItem(kind="file_path", source="stub-grep", path=f"f{i}.py", content="ok")
        for i in range(3)
    )
    gate_items = Gate(
        StubRouter("code_help"),
        Policy(max_context_chars=500, max_context_items=2),
        specialists={"code_help": StubEnrichSpecialist(items=many_items)},
    )
    too_many = gate_items.analyze(req)
    assert too_many.route == "fallback"
    assert too_many.reason == "context_too_many_items"
    assert too_many.context == ()


def test_solve_and_enrich_use_separate_policy_thresholds(tmp_path):
    # Score 0.50 / margin 0.10 passes enrich (0.40 / 0.08) but fails solve (0.60 / 0.15).
    policy = Policy(
        min_score=0.60,
        min_margin=0.15,
        enrich_min_score=0.40,
        enrich_min_margin=0.08,
    )
    solve_specialist = StubSolveSpecialist()
    solve_decision = Gate(
        StubRouter("detect_language", score=0.50, margin=0.10),
        policy,
        specialists={"detect_language": solve_specialist},
    ).analyze(Request("Jaki to język?", target_text="Bonjour"))
    assert solve_decision.route == "fallback"
    assert solve_decision.reason == "low_confidence"
    assert not solve_specialist.calls

    enrich_specialist = StubEnrichSpecialist()
    enrich_decision = Gate(
        StubRouter("code_help", score=0.50, margin=0.10),
        policy,
        specialists={"code_help": enrich_specialist},
    ).analyze(Request("Znajdź funkcję", workspace=tmp_path))
    assert enrich_decision.route == "enrich"
    assert enrich_decision.completed is False
    assert len(enrich_specialist.calls) == 1


def test_gate_accepts_swappable_non_ml_router(tmp_path):
    class RuleRouter:
        labels = ("code_help", "other")

        model_version = "stub"

        def predict(self, text: str) -> Prediction:
            label = "code_help" if "grep" in text else "other"
            return Prediction(
                label=label,
                score=0.95,
                margin=0.9,
                model_version="rules-fixture",
                scores={label: 0.95},
                score_kind="heuristic",
            )

    gate = Gate(RuleRouter(), specialists={"code_help": StubEnrichSpecialist()})
    decision = gate.analyze(Request("grep main.py", workspace=tmp_path))
    assert decision.route == "enrich"
    assert decision.prediction is not None
    assert decision.prediction.model_version == "rules-fixture"


def test_decision_and_context_item_invariants_and_path_serialization(tmp_path):
    req = Request("Znajdź błąd", workspace=tmp_path, extra={"nested": tmp_path / "a.py"})
    with pytest.raises(ValueError):
        Decision(req, "enrich", "bad", completed=True)
    with pytest.raises(ValueError):
        Decision(req, "local", "bad", completed=False)
    with pytest.raises(ValueError):
        Decision(req, "fallback", "bad", result={"k": "v"})
    with pytest.raises(ValueError):
        Decision(req, "local", "bad", completed=True, context=(ContextItem("note", "s"),))

    with pytest.raises(ValueError):
        ContextItem(kind="note", source="   ")
    with pytest.raises(ValueError):
        ContextItem(kind="file_slice", source="s", start_line=0)
    with pytest.raises(ValueError):
        ContextItem(kind="file_slice", source="s", end_line=0)
    with pytest.raises(ValueError):
        ContextItem(kind="file_slice", source="s", start_line=10, end_line=5)
    with pytest.raises(ValueError):
        ContextItem(kind="note", source="s", score=math.nan)

    item = ContextItem(kind="note", source="s", content="hello")
    with pytest.raises(ValueError):
        SpecialistOutcome("", "solve", True, "ok", "v1", payload={"a": 1})
    with pytest.raises(ValueError):
        SpecialistOutcome("s", "solve", True, "   ", "v1", payload={"a": 1})
    with pytest.raises(ValueError):
        SpecialistOutcome("s", "solve", True, "ok", "v1", payload={"a": 1}, latency_ms=-1.0)
    with pytest.raises(ValueError):
        SpecialistOutcome("s", "solve", True, "ok", "v1")
    with pytest.raises(ValueError):
        SpecialistOutcome("s", "solve", True, "ok", "v1", payload={"a": 1}, context=(item,))
    with pytest.raises(ValueError):
        SpecialistOutcome("s", "enrich", True, "ok", "v1")
    with pytest.raises(ValueError):
        SpecialistOutcome("s", "enrich", True, "ok", "v1", payload={"a": 1}, context=(item,))
    with pytest.raises(ValueError):
        SpecialistOutcome("s", "solve", False, "abstain", "v1", payload={"a": 1})
    with pytest.raises(ValueError):
        SpecialistOutcome("s", "enrich", False, "abstain", "v1", context=(item,))

    gate = Gate(StubRouter("code_help"), specialists={"code_help": StubEnrichSpecialist()})
    decision = gate.analyze(req)
    payload = serialize_decision(decision)
    encoded = json.dumps(payload, allow_nan=False)
    decoded = json.loads(encoded)
    assert decoded["request"]["workspace"] == str(tmp_path)
    assert decoded["request"]["extra"]["nested"] == str(tmp_path / "a.py")
    assert decoded["route"] == "enrich"
    assert decoded["context"][0]["path"] == "src/app.py"


def test_context_budget_counts_source_and_path_not_only_content():
    long_path = ContextItem(kind="file_path", source="grep", path="a/" * 30 + "x.py")
    assert context_item_chars(long_path) == len("grep") + len(long_path.path or "")
    policy = Policy(max_context_chars=50)
    assert policy.context_rejection_reason((long_path,)) == "context_budget_exceeded"

    short = ContextItem(kind="note", source="s", content="x" * 49)
    assert policy.context_rejection_reason((short,)) is None
    one_over = ContextItem(kind="note", source="ss", content="x" * 49)
    assert policy.context_rejection_reason((one_over,)) == "context_budget_exceeded"
